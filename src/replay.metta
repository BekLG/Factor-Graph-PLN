; Checkpoint scenarios carry joint mass, conditional initial state and transition.
; Window rows are unabsorbed observations, indexed by capture ticks, not arrival.
(= (Replay.first (Frame $id $arrival $clock $l $h))
   (car-atom (msort (VE.names $clock))))
(= (Replay.put (WindowState $v $rows $dirty) $f)
   (let* (((Frame $id $arrival $clock $l $h) $f)
          ($old (if (is-member $id (VE.names $rows)) (VE.get $id $rows) $f)))
     (if (is-member ($id $f) $rows) (WindowState $v $rows $dirty)
       (WindowState (+ $v 1) (cons-atom ($id $f) (Ledger.without $rows $id))
         (min (Replay.first $old) (Replay.first $f))))))
(= (Replay.chain $t $end)
   (if (>= $t $end) ()
       (cons-atom (Param transition (($t 2) ((+ $t 1) 2))) (Replay.chain (+ $t 1) $end))))
; Marginalize one latent capture time by addition inside a single potential.
(= (Replay.like $clock $l $h $sum)
   (if (== $clock ()) $sum
     (let* ((($t $w) (car-atom $clock)) ($tail (cdr-atom $clock)))
       ((Replay.like $tail $l $h (+ $sum (* $w $l)))
        (Replay.like $tail $l $h (+ $sum (* $w $h)))))))
(= (Replay.factor (Frame $id $arrival $clock $l $h))
   (Factor (collapse (let ($t $w) (superpose $clock) ($t 2))) (Replay.like $clock $l $h 0)))
(= (Replay.point $chain $obs $q (Case $h $b))
   (let* (($fs (collapse (let $f (superpose $chain) (Infer.bind $f $b))))
          ($out (VE.run (append $fs $obs) $q () ())))
     (if (or (== $out Unsupported) (== $h 0)) Skip
       (let (Exact $z $ze (Belief $x $p)) $out
         (Point (+ (VE.log $h) $z) (index-atom $p 1))))))
(= (Replay.solve (WindowState $v $rows $dirty) (Checkpoint $start $cases) $end $q)
   (let* (($obs (collapse (let ($id $f) (superpose $rows) (Replay.factor $f))))
          ($chain (cons-atom (Param initial (($start 2))) (Replay.chain $start $end)))
          ($times (VE.names (VE.axes $obs))))
     (if (or (< (min $dirty $q) $start) (> $q $end)) WiderReplay
       (if (and (BP.valid $obs)
                (== (subtraction-atom $times (VE.names (VE.axes
                     (collapse (let (Param $p $s) (superpose $chain) (Factor $s Unit)))))) ()))
         (Replay $v $dirty (Infer.moments (collapse (let $c (superpose $cases)
                                  (Replay.point $chain $obs $q $c)))))
         WiderReplay))))
