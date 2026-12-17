; Temporal PLN for PeTTa. Load trueagi-io/PLN/lib_pln.metta first.
; Proof nodes are native Sentence records. Only their labels acquire time.
; A rule's context must include the binding, time unit and model version.
(= (FG.lead $d (At $ctx $t $x)) (At $ctx (+ $t $d) $x))
(= (FG.lag $d (At $ctx $t $x)) (At $ctx (- $t $d) $x))
(= (FG.shift $d (Sentence ((At $ctx $t $x) $v) $ids))
   (Sentence ((At $ctx (+ $t $d) $x) $v) $ids))
(= (FG.ground $t (Sentence ((Predict $ctx $p $q $d) $v) $ids))
   (Sentence ((Implication (At $ctx $t $p) (At $ctx (+ $t $d) $q)) $v) $ids))
(= (FG.lift (Sentence ((Implication (At $ctx $t $p) (At $ctx $u $q)) $v) $ids))
   (if (>= $u $t) (Sentence ((Predict $ctx $p $q (- $u $t)) $v) $ids) (empty)))

(= (FG.mp (Sentence ((At $ctx $t $x) $a) $i)
          (Sentence ((Predict $ctx $x $y $d) $b) $j))
   (if (and (>= $d 0) (StampDisjoint $i $j))
       (Sentence ((At $ctx (+ $t $d) $y) (Truth_ModusPonens $a $b)) (StampConcat $i $j))
       (empty)))

; Marginal STVs are supplied in the same order as vanilla's STV lookups.
(= (FG.td (Sentence ((Predict $ctx $x $y $d) $u) $i)
          (Sentence ((Predict $ctx $y $z $e) $v) $j)
          $a $b $c)
   (if (and (and (>= $d 0) (>= $e 0)) (StampDisjoint $i $j))
       (Sentence ((Predict $ctx $x $z (+ $d $e)) (Truth_Deduction $a $b $c $u $v))
                 (StampConcat $i $j))
       (empty)))
(= (FG.revise (Sentence ($x $a) $i) (Sentence ($x $b) $j))
   (if (StampDisjoint $i $j)
       (Sentence ($x (Truth_Revision $a $b)) (StampConcat $i $j))
       (empty)))
(= (FG.neg (Sentence ((At $ctx $t $x) $a) $i))
   (Sentence ((At $ctx $t (Not $x)) (Truth_Negation $a)) $i))
(= (FG.tv (Sentence ($x $a) $i)) $a)

; Immutable graph = one star per keyed predictive rule.
; Trial id identifies one primitive observation, not a proof path.
; A factor records trigger probability p and likelihood (L0,L1).
(= (FG.id (Trial $id $t $p $obs)) $id)
(= (FG.drop $id $xs)
   (if (== $xs ()) ()
       (let* (($h (car-atom $xs)) ($r (FG.drop $id (cdr-atom $xs))))
         (if (== $id (FG.id $h)) $r (cons-atom $h $r)))))
(= (FG.unit $x) (and (>= $x 0) (<= $x 1)))
(= (FG.like Pending) (Pair 1 1))
(= (FG.like Hit) (Pair 0 1))
(= (FG.like Miss) (Pair 1 0))
(= (FG.like (Sensor $l $h))
   (if (and (>= $l 0) (>= $h 0)) (Pair $l $h) (empty)))
(= (FG.new (Predict $ctx $x $y $d) $a $b $base)
   (if (and (and (> $a 0) (> $b 0)) (and (>= $d 0) (FG.unit $base)))
       (Graph (Predict $ctx $x $y $d) $a $b $base ()) (empty)))
(= (FG.put (Graph (Predict $ctx $x $y $d) $a $b $base $xs)
           $id (At $ctx $t $x) $p (At $ctx $u $y) $obs)
   (if (and (== (+ $t $d) $u) (FG.unit $p))
       (let (Pair $l $h) (FG.like $obs)
         (Graph (Predict $ctx $x $y $d) $a $b $base
                (cons-atom (Trial $id $t $p $obs) (FG.drop $id $xs))))
       (empty)))
(= (FG.remove (Graph $key $a $b $base $xs) $id)
   (Graph $key $a $b $base (FG.drop $id $xs)))

; Predictive implication direct introduction. Ignore missing labels,
; uncertain triggers and sensors. Stamps track only the actual counts.
(= (FG.count $xs $h $f $ids)
   (if (== $xs ()) (Counts $h $f (msort $ids))
       (let* (((Trial $id $t $p $obs) (car-atom $xs)) ($r (cdr-atom $xs)))
         (if (and (>= $p 1) (== $obs Hit))
             (FG.count $r (+ $h 1) $f (cons-atom $id $ids))
             (if (and (>= $p 1) (== $obs Miss))
                 (FG.count $r $h (+ $f 1) (cons-atom $id $ids))
                 (FG.count $r $h $f $ids))))))
(= (FG.direct (Graph $key $a $b $base $xs) $k)
   (let* (((Counts $h $f $ids) (FG.count $xs 0 0 ())) ($n (+ $h $f)))
     (if (and (> $n 0) (> $k 0))
         (Sentence ($key (stv (/ $h $n) (Truth_w2c (/ $n $k)))) $ids)
         (empty))))


; Factor -> rule: represent an affine likelihood by its values at 0 and 1.
(= (FG.dot $p (Pair $l $h)) (+ (* (- 1 $p) $l) (* $p $h)))
(= (FG.in $base (Trial $id $t $p $obs))
   (let* (((Pair $l $h) (FG.like $obs))
          ($off (* (- 1 $p) (FG.dot $base (Pair $l $h)))))
     (Pair (+ $off (* $p $l)) (+ $off (* $p $h)))))

; Mix a b weights Z means sum_j w_j Beta(a+j,b+len(weights)-1-j).
; Merge neighboring branches while splitting each coefficient. For a hard
; success/failure only the shared offset needs changing.
(= (FG.total $ws)
   (if (== $ws ()) 0 (+ (car-atom $ws) (FG.total (cdr-atom $ws)))))
(= (FG.scale $ws $z)
   (if (== $ws ()) ()
       (cons-atom (/ (car-atom $ws) $z) (FG.scale (cdr-atom $ws) $z))))
(= (FG.split $ws $a $sum $l $h $carry)
   (if (== $ws ()) ($carry)
       (let* (($w (car-atom $ws)) ($m (/ $a $sum))
              ($lo (* $l (* $w (- 1 $m)))) ($hi (* $h (* $w $m))))
         (cons-atom (+ $carry $lo)
            (FG.split (cdr-atom $ws) (+ $a 1) $sum $l $h $hi)))))
(= (FG.update (Mix $a $b $ws $e) (Pair $l $h))
   (let* (($sum (+ (+ $a $b) (- (size-atom $ws) 1)))
          ($parts (FG.split $ws $a $sum $l $h 0))
          ($z (FG.total $parts)))
     (if (> $z 0)
         (let $new (* $z $e)
           (if (and (<= $l $h) (>= $l $h)) (Mix $a $b $ws $new)
             (if (<= $l 0)
                 (Mix (+ $a 1) $b (FG.scale (cdr-atom $parts) $z) $new)
                 (if (<= $h 0)
                     (Mix $a (+ $b 1) (FG.scale (FG.init $parts) $z) $new)
                     (Mix $a $b (FG.scale $parts $z) $new)))))
         (empty))))
(= (FG.init $xs)
   (if (== (cdr-atom $xs) ()) ()
       (cons-atom (car-atom $xs) (FG.init (cdr-atom $xs)))))
(= (FG.fold $base $xs $mix)
   (if (== $xs ()) $mix
       (FG.fold $base (cdr-atom $xs)
         (FG.update $mix (FG.in $base (car-atom $xs))))))
(= (FG.posterior (Graph $key $a $b $base $xs))
   (FG.fold $base $xs (Mix $a $b (1) 1)))
(= (FG.moment $ws $a $sum $order)
   (if (== $ws ()) 0
       (let* (($m (/ $a $sum))
              ($v (if (== $order 1) $m (* $m (/ (+ $a 1) (+ $sum 1))))))
         (+ (* (car-atom $ws) $v) (FG.moment (cdr-atom $ws) (+ $a 1) $sum $order)))))
(= (FG.mean (Mix $a $b $ws $z))
   (FG.moment $ws $a (+ (+ $a $b) (- (size-atom $ws) 1)) 1))
(= (FG.variance (Mix $a $b $ws $z))
   (let* (($s (+ (+ $a $b) (- (size-atom $ws) 1)))
          ($m (FG.moment $ws $a $s 1)))
     (max 0 (- (FG.moment $ws $a $s 2) (* $m $m)))))
; Rule -> trial excludes that trial's own incoming likelihood.
(= (FG.cavity $graph $id) (FG.posterior (FG.remove $graph $id)))
(= (FG.out (Graph $key $a $b $base $xs) $id $p)
   (let $m (FG.mean (FG.cavity (Graph $key $a $b $base $xs) $id))
     (+ (* $p $m) (* (- 1 $p) $base))))
(= (FG.condition $q (Pair $l $h))
   (/safe (* $q $h) (FG.dot $q (Pair $l $h))))
(= (FG.find $id $xs)
   (if (== $xs ()) (empty)
       (if (== $id (FG.id (car-atom $xs))) (car-atom $xs)
           (FG.find $id (cdr-atom $xs)))))
(= (FG.event (Graph $key $a $b $base $xs) $id)
   (let (Trial $id $t $p $obs) (FG.find $id $xs)
      (FG.condition (FG.out (Graph $key $a $b $base $xs) $id $p) (FG.like $obs))))

; Fixed-parameter binary time chain. A step is (Step persistence onset L0 L1).
(= (FG.next $q (Step $r $g $l $h))
   (FG.condition (FG.dot $q (Pair $g $r)) (Pair $l $h)))
(= (FG.filter $q $steps)
   (if (== $steps ()) $q
       (FG.filter (FG.next $q (car-atom $steps)) (cdr-atom $steps))))
(= (FG.backstep (Step $r $g $l $h) (Pair $x $y))
   (let $msg (Pair (* $l $x) (* $h $y))
     (Pair (FG.dot $g $msg) (FG.dot $r $msg))))
(= (FG.backward $steps)
   (if (== $steps ()) (Pair 1 1)
       (FG.backstep (car-atom $steps) (FG.backward (cdr-atom $steps)))))
(= (FG.smooth $filtered $future)
   (FG.condition $filtered (FG.backward $future)))


; An explicit path keeps the distinction between chained MP and TD.
(= (FG.path $fact $links)
   (if (== $links ()) $fact
       (FG.path (FG.mp $fact (car-atom $links)) (cdr-atom $links))))
; Ground a list of (Anchor t sentence) records for the native agenda.
(= (FG.edges $rules)
   (if (== $rules ()) ()
       (let (Anchor $t $link) (car-atom $rules)
         (cons-atom (FG.ground $t $link) (FG.edges (cdr-atom $rules))))))
(= (FG.query $facts $rules $target $steps)
   (PLN.Query (append $facts (FG.edges $rules)) $target $steps))

; Trace compiler. Each row belongs to the graph's context and binding.
; Supply rows in arrival order. Corrections replace earlier IDs.
(= (FG.ingest (Graph (Predict $ctx $x $y $d) $a $b $base $xs)
              (Row $id $t $p $u $obs))
   (FG.put (Graph (Predict $ctx $x $y $d) $a $b $base $xs)
           $id (At $ctx $t $x) $p (At $ctx $u $y) $obs))
(= (FG.trace $graph $rows)
   (if (== $rows ()) $graph
       (FG.trace (FG.ingest $graph (car-atom $rows)) (cdr-atom $rows))))


; Factor -> trigger likelihood, then combine with the original trigger prior.
; This posterior is diagnostic. Feeding it back as a new trigger would recycle evidence.
(= (FG.trigger (Graph $key $a $b $base $xs) $id)
   (let* (((Trial $id $t $p $obs) (FG.find $id $xs))
          ($like (FG.like $obs))
          ($m (FG.mean (FG.cavity (Graph $key $a $b $base $xs) $id))))
     (FG.condition $p (Pair (FG.dot $base $like) (FG.dot $m $like)))))

; Joint readout. Graph evidence and proof stamps remain separate namespaces.
; Requires a nonempty direct batch and a compatible, disjoint fact.
(= (FG.answer $graph $k (Sentence ((At $ctx $t $x) (stv $s $c)) $ids))
   (let* (($rule (FG.direct $graph $k))
          ($proof (FG.mp (Sentence ((At $ctx $t $x) (stv $s $c)) $ids) $rule))
          ($mix (FG.posterior $graph)))
     (Answer $proof (Parameter (FG.mean $mix) (FG.variance $mix)))))
