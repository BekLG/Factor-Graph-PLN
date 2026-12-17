; A parameter binding owns its entire table across all occurrences.
(= (Infer.bind (Factor $s $t) $b) (Factor $s $t))
(= (Infer.bind (Param $p $s) $b)
   (if (is-member $p (VE.names $b)) (Factor $s (VE.get $p $b)) (Factor () ())))
(= (Infer.case $fs $q $i $ev $mode (Case $h $b))
   (if (== $h 0) Skip
     (let $g (collapse (let $f (superpose $fs) (Infer.bind $f $b)))
       (if (and (and (> $h 0) (BP.distinct (VE.names $b))) (BP.valid $g))
         (let $base (VE.run $g $q () ())
           (if (== $base Unsupported) Invalid
             (let $out (VE.run $g $q $ev ())
               (if (== $out Unsupported) Skip
                 (let (Exact $z $ze (Belief $x $row)) $out
                   (Point (+ (VE.log $h) (if (== $mode Prior) (- $ze $z) 0))
                          (index-atom $row $i))))))) Invalid))))
(= (Infer.max $ls $m)
   (if (== $ls ()) $m (Infer.max (cdr-atom $ls) (max $m (car-atom $ls)))))
(= (Infer.weight Skip $m) 0)
(= (Infer.weight (Point $l $x) $m) (pow-math 2.718281828459045 (- $l $m)))
(= (Infer.sum $vs $ws)
   (FG.total (BP.mul $vs $ws)))
(= (Infer.value Skip) 0)
(= (Infer.value (Point $l $x)) $x)
(= (Infer.moments $rows)
   (let $ls (collapse (let (Point $l $x) (superpose $rows) $l))
     (if (is-member Invalid $rows) Invalid
       (if (== $ls ()) Unsupported
         (let* (($m (Infer.max $ls (car-atom $ls)))
                ($ws (BP.norm (collapse (let $r (superpose $rows) (Infer.weight $r $m)))))
                ($vs (collapse (let $r (superpose $rows) (Infer.value $r))))
                ($mu (Infer.sum $vs $ws))
                ($ds (collapse (let $v (superpose $vs) (- $v $mu)))))
            (Moments $mu (Infer.sum (BP.mul $ds $ds) $ws) $ws (/ 1 (Infer.sum $ws $ws))))))))
(= (Infer.run $fs $q $i $ev $mode $cases)
   (if (or (== $mode Prior) (== $mode Posterior))
     (Infer.moments (collapse (let $c (superpose $cases) (Infer.case $fs $q $i $ev $mode $c))))
     Invalid))
