from .locks import MODES


def score(report):
    values = []
    for f in report.findings:
        f.weight = [1, 3, 5, 10, 40, 50, 60, 70][MODES.index(f.lock)]
        if not f.metadata or f.metadata["rows"] < 0:
            continue
        rows, size = f.metadata["rows"], f.metadata["bytes"]
        f.multiplier = (
            1.2
            if rows > 1000000 or size > 500 * 2**20
            else 0.3 if rows < 10000 and size < 10 * 2**20 else 0.8
        )
        f.score = min(100, round((f.weight + 30 * (f.rewrite == "Yes")) * f.multiplier))
        values.append(f.score)
    report.score = max(values, default=None)
    return report
