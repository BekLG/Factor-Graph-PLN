; Two-level region graph: user-partitioned factors form outer regions,
; shared singleton variables form the inner regions. One copy per occurrence.
(= (Region.merge $groups $budget)
   (if (== $groups ()) ()
     (let* (($fs (car-atom $groups)) ($axes (VE.axes $fs)))
       (cons-atom (VE.project $fs $axes) (Region.merge (cdr-atom $groups) $budget)))))
(= (Region.peak $groups)
   (if (== $groups ()) 0
     (max (* 8 (Plan.cells (VE.axes (car-atom $groups)))) (Region.peak (cdr-atom $groups)))))
(= (Region.run $groups $budget $limit)
   (let $bytes (Region.peak $groups)
     (if (> $bytes $budget) (OverBudget $bytes)
       (BP.run (Region.merge $groups $budget) $limit 0.0000000000001 1))))
