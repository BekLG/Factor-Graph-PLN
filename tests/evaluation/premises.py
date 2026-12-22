"""Explicit native premises, independent of probabilistic datasets."""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Premise:
    terms: tuple
    strength: float
    confidence: float
    stamp: int
    context: str = 'Lab'
    tick: int = 0

    def __post_init__(self):
        if (len(self.terms) not in (1,2) or
                any(not re.fullmatch('[A-Z][A-Za-z0-9]*',x) for x in self.terms) or
                any(type(x) not in (float,int) or not 0 <= x <= 1
                    for x in (self.strength,self.confidence)) or
                type(self.stamp) is not int or self.stamp < 1):
            raise ValueError('invalid native premise')

    def sentence(self):
        term = self.terms[0] if len(self.terms)==1 else '(Implication '+' '.join(self.terms)+')'
        return f'(Sentence ({term} (stv {self.strength} {self.confidence})) ({self.stamp}))'


def controls():
    a = Premise(('A',),.6,.5,1)
    ab = Premise(('A','B'),.8,.75,2)
    bc = Premise(('B','C'),.7,.75,3)
    return {
        'chain': ((a,ab,bc),'C'),
        'diamond': ((a,ab,Premise(('A','D'),.65,.75,4),bc,Premise(('D','C'),.9,.75,5)),'C'),
        'cycle': ((a,ab,bc,Premise(('C','A'),.4,.7,6)),'C'),
        'unsupported': ((a,ab),'Z'),
        'retract': ((ab,bc),'C'),
        'duplicate': ((a,a,ab),'B'),
        'distinct': ((a,Premise(('A',),.6,.5,7),ab),'B'),
        'overlap': ((a,Premise(('A','B'),.8,.75,1)),'B'),
    }
