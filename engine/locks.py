MODES = "ACCESS SHARE|ROW SHARE|ROW EXCLUSIVE|SHARE UPDATE EXCLUSIVE|SHARE|SHARE ROW EXCLUSIVE|EXCLUSIVE|ACCESS EXCLUSIVE".split(
    "|"
)
# One-based mode numbers from PostgreSQL lockdefs.h
CONFLICTS = ["8", "78", "5678", "45678", "34678", "345678", "2345678", "12345678"]


def impact(mode):
    conflicts = [MODES[int(i) - 1] for i in CONFLICTS[mode - 1]]
    return dict(
        lock=MODES[mode - 1],
        conflicts=conflicts,
        reads=mode == 8,
        writes=mode >= 5,
        queue=mode >= 5,
    )
