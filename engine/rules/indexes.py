def index(node, ctx, fresh, emit):
    if node.concurrent and ctx.transaction:
        emit(2, 4, scan="Rejected before execution")
    elif not node.concurrent and not fresh:
        emit(1, 5, scan="Index build", auto=not ctx.transaction)
