; Dense factor contractions only. Native PLN remains in PeTTa.
(= (Fast.run $fs $limit $tol $rate)
   (py-call (fgscale.solve $fs $limit $tol $rate)))
