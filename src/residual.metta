(= (Fast.residual $fs $budget $tol $rate $fair)
   (py-call (fgscale.asynchronous $fs $budget $tol $rate $fair)))
