def on_mousewheel(event, scrollable_frame):
    """Standard mouse wheel scroll handler for CTkScrollableFrame"""
    canvas = getattr(scrollable_frame, "_canvas", None)
    if not canvas:
        canvas = getattr(scrollable_frame, "_parent_canvas", None)

    if canvas:
        if event.num == 4 or (hasattr(event, "delta") and event.delta > 0):
            canvas.yview_scroll(-1, "units")
        elif event.num == 5 or (hasattr(event, "delta") and event.delta < 0):
            canvas.yview_scroll(1, "units")


def enable_scroll_propagation(widget, scrollable_frame, ignore_widgets=None):
    """Recursively binds mouse wheel events to propagate to the scrollable frame."""
    if ignore_widgets is None:
        ignore_widgets = []

    for child in widget.winfo_children():
        if child in ignore_widgets:
            continue

        try:
            child.bind("<MouseWheel>", lambda e: on_mousewheel(e, scrollable_frame))
            child.bind("<Button-4>", lambda e: on_mousewheel(e, scrollable_frame))
            child.bind("<Button-5>", lambda e: on_mousewheel(e, scrollable_frame))
        except NotImplementedError:
            pass  # Some CTk widgets (like CTkSegmentedButton) do not support bind()

        enable_scroll_propagation(child, scrollable_frame, ignore_widgets)
