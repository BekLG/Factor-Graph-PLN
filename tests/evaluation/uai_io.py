"""UAI competition files use log10. Solvers consume and return natural logs."""
from dataclasses import dataclass
from math import fsum, isfinite, log

from fgscale.importers import Model, uai


@dataclass(frozen=True)
class Request:
    task: str
    model: Model

    def __post_init__(self):
        if self.task not in ('MAR', 'PR'):
            raise ValueError('unsupported UAI task')

    @classmethod
    def load(cls, row, archive):
        path = row['member']
        return cls(row['task'], uai(archive.read(path).decode(), row['id'],
                                    archive.read(path+'.evid').decode()))

    @property
    def targets(self):
        observed = dict(self.model.evidence)
        return tuple(x for x in self.model.domains if x not in observed) if self.task == 'MAR' else ()

    def _validated(self, rows):
        domains = self.model.domains
        observed = dict(self.model.evidence)
        if set(rows) - domains.keys():
            raise ValueError('unknown marginal')
        result = {}
        for x, states in domains.items():
            point = tuple(float(i == observed[x]) for i in range(len(states))) if x in observed else ()
            row = tuple(rows.get(x, point))
            if (len(row) != len(states) or any(not 0 <= p <= 1 for p in row)
                    or abs(fsum(row)-1) > 1e-8 or (point and row != point)):
                raise ValueError(f'invalid marginal for {x}')
            result[x] = row
        return result

    def write(self, answer):
        if self.task == 'PR':
            if not isfinite(answer):
                raise ValueError('a finite ln Z is required')
            return f'PR\n{answer/log(10)}\n'
        rows = self._validated(answer)
        fields = [str(len(rows))]
        for row in rows.values():
            fields.append(str(len(row)))
            fields.extend(str(float(v)) for v in row)
        return 'MAR\n' + ' '.join(fields) + '\n'

    def read(self, text):
        header, _, data = text.strip().partition('\n')
        if header.strip() != self.task:
            raise ValueError('wrong result task')
        tokens = data.split()
        if '-BEGIN-' in tokens:
            tokens = tokens[len(tokens)-tokens[::-1].index('-BEGIN-'):]
        if self.task == 'PR':
            if len(tokens) != 1:
                raise ValueError('expected one log10 partition value')
            value = float(tokens[0])*log(10)
            if not isfinite(value):
                raise ValueError('invalid partition value')
            return value
        fields = iter(tokens)
        rows = {}
        try:
            if int(next(fields)) != len(self.model.variables):
                raise ValueError('wrong variable count')
            for x, states in self.model.domains.items():
                if int(next(fields)) != len(states):
                    raise ValueError('wrong cardinality')
                rows[x] = [float(next(fields)) for _ in states]
        except StopIteration as exc:
            raise ValueError('truncated MAR solution') from exc
        if next(fields, None) is not None:
            raise ValueError('trailing MAR data')
        return self._validated(rows)
