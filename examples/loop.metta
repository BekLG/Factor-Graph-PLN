; A shared prior and three edges. Query C using both semantics.
!(println! (PLN.Query
  ((Sentence (A (stv 0.6 0.5)) (1))
   (Sentence ((Implication A B) (stv 0.8 0.75)) (2))
   (Sentence ((Implication B C) (stv 0.7 0.75)) (3))
   (Sentence ((Implication C A) (stv 0.5 0.75)) (4))) C 12))

!(println! (BP.run
  ((Factor ((A 2)) (0.4 0.6))
   (Factor ((A 2) (B 2)) ((0.98 0.02) (0.2 0.8)))
   (Factor ((B 2) (C 2)) ((0.98 0.02) (0.3 0.7)))
   (Factor ((C 2) (A 2)) ((0.98 0.02) (0.5 0.5))))
  150 0.000000001 0.8))
