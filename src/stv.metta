;; Confidence-aware compiler from PLN sentences to binary factors.
;; A source is (Sentence (X (stv s c)) ids). An arc is
;; (Sentence ((Implication X Y) (stv s c)) ids). Arc rows keep the 0.02
;; fallback of native modus ponens for a false antecedent.

;; Merge sentences on one term, then give one factor per term.
;; Mode Plugin uses s. Mode Jeffreys uses the Beta(0.5, 0.5) posterior mean.
(= (STV.compile $kb $mode)
   (map-atom (STV.params $kb $mode) $param (STV.factor $param)))

;; Exact marginal of each target, with a confidence from parameter
;; uncertainty only. It does not hold native proof confidence.
(= (STV.beliefs $kb $targets $mode)
   (let $params (STV.params $kb $mode)
     (map-atom $targets $x (STV.belief $params $x))))

(= (STV.params $kb $mode)
   (map-atom (STV.merge $kb) $sentence (STV.param $mode $sentence)))

;; The first sentence on a term fixes the position of its factor.
(= (STV.merge $kb)
   (foldl-atom $kb () $acc $sentence (STV.insert $acc $sentence)))
(= (STV.key (Sentence ($term $tv) $ids)) $term)
;; Terms in $acc are unique, so is-member gives one answer.
(= (STV.insert $acc (Sentence ($term $tv) $ids))
   (if (is-member $term (map-atom $acc $old (STV.key $old)))
       (map-atom $acc $old (STV.absorb $old (Sentence ($term $tv) $ids)))
       (append $acc ((Sentence ($term $tv) $ids)))))
;; Disjoint stamps: PLN revision. Overlapping stamps share evidence, and
;; revision would count it two times. Then keep the sentence with the
;; higher confidence, or the earlier sentence on a tie.
(= (STV.absorb (Sentence ($term (stv $s1 $c1)) $i) (Sentence ($other (stv $s2 $c2)) $j))
   (if (== $term $other)
       (if (StampDisjoint $i $j)
           (FG.revise (Sentence ($term (stv $s1 $c1)) $i) (Sentence ($term (stv $s2 $c2)) $j))
           (if (< $c1 $c2)
               (Sentence ($term (stv $s2 $c2)) $j)
               (Sentence ($term (stv $s1 $c1)) $i)))
       (Sentence ($term (stv $s1 $c1)) $i)))

;; (Param term weight variance). Beta(a, b) has a = s*n + 0.5,
;; b = (1-s)*n + 0.5 and n = c/(1-c). Its mean (s*n + 0.5)/(n + 1) is
;; c*s + (1-c)*0.5, and its variance m(1-m)/(n + 2) is m(1-m)(1-c)/(2-c).
;; These forms need no division by 1-c, so c = 1 is valid.
(= (STV.param $mode (Sentence ($term (stv $s $c)) $ids))
   (let $mean (+ (* $c $s) (* (- 1 $c) 0.5))
     (Param $term (STV.point $mode $s $mean)
            (/ (* (* $mean (- 1 $mean)) (- 1 $c)) (- 2 $c)))))
(= (STV.point Plugin $s $mean) $s)
(= (STV.point Jeffreys $s $mean) $mean)

(= (STV.factor (Param $term $theta $var))
   (case $term
     (((Implication $from $to)
       (Factor (($from 2) ($to 2)) ((0.98 0.02) ((- 1 $theta) $theta))))
      ($node (Factor (($node 2)) ((- 1 $theta) $theta))))))

;; P(x = 1) by exact variable elimination.
(= (STV.marginal $params $x)
   (let (Exact $z $ze (Belief $x ($no $yes)))
        (VE.run (map-atom $params $param (STV.factor $param)) $x () ())
     $yes))

;; First-order delta method: Var[p] = sum_i (dp/dtheta_i)^2 Var[theta_i].
;; n_eff = p(1-p)/Var[p] - 1, clipped at 0, and c = n_eff/(n_eff + 1).
;; With no parameter variance the marginal is certain, so c = 1.
(= (STV.belief $params $x)
   (let* (($p (STV.marginal $params $x))
          ($var (FG.total (map-atom $params $param (STV.spread $params $x $param))))
          ($c (if (> $var 0)
                  (Truth_w2c (max 0 (- (/ (* $p (- 1 $p)) $var) 1)))
                  1)))
     (Belief $x (stv $p $c))))
;; Read c on the logit scale: inverse-logit(logit(p) -/+ z*sd) with
;; sd = 1/sqrt(p(1-p)(n_eff + 1)) and n_eff = c/(1-c), so sd = sqrt((1-c)/(p(1-p))).
;; Edge cases: c = 1 gives (p, p). p = 0 or 1 with c < 1 has no finite logit,
;; so it gives the limit (0, 1). c = 0 uses the formula (Var[p] = p(1-p)).
;; Both bounds use e^-d with d = z*sd >= 0, so a large d cannot overflow.
(= (STV.interval (Belief $x (stv $p $c)) $z)
   (if (>= $c 1)
       (Interval $x $p $p)
       (if (or (<= $p 0) (>= $p 1))
           (Interval $x 0 1)
           (let $e (pow-math 2.718281828459045
                             (- 0 (* $z (sqrt-math (/ (- 1 $c) (* $p (- 1 $p)))))))
             (Interval $x (/ (* $p $e) (+ (- 1 $p) (* $p $e)))
                          (/ $p (+ $p (* (- 1 $p) $e))))))))
;; Central difference with h = 1e-4 and a re-solve, cut at 0 and 1.
(= (STV.spread $params $x (Param $term $theta $var))
   (let* (($hi (min 1 (+ $theta 0.0001)))
          ($lo (max 0 (- $theta 0.0001)))
          ($slope (/ (- (STV.marginal (STV.with $params $term $hi) $x)
                        (STV.marginal (STV.with $params $term $lo) $x))
                     (- $hi $lo))))
     (* (* $slope $slope) $var)))
;; Terms are unique after the merge, so one parameter changes.
(= (STV.with $params $term $theta)
   (map-atom $params $param (STV.set $param $term $theta)))
(= (STV.set (Param $key $old $var) $term $theta)
   (if (== $key $term) (Param $key $theta $var) (Param $key $old $var)))
