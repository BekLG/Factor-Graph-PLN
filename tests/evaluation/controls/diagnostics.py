"""Replay stamped proofs from the ConceptNet controls."""


def replay(x, y, links, stamps):
    """Replay a single MP chain only. Branching revisions require a proof tree."""
    if len(set(stamps))!=len(stamps) or 0 not in stamps:
        return None
    pending = set(stamps)-{0}
    tv = (1.,1.)
    while pending:
        choices = {i:(b,s,c) for i,a,b,s,c in links if i in pending and a==x}
        if len(choices)!=1:
            return None
        i,(x,s,c) = choices.popitem()
        pending.remove(i)
        a,k = tv
        tv = (a*s+.02*(1-a),a*s*k*c)
    return tv if x==y else None
