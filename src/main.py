"""נקודת הכניסה להפעלת ממשק חיפוש המוצרים בדפדפן."""

if __package__:
    from . import ui
else:
    import ui


def main() -> None:
    """מפעיל את ממשק החיפוש בדפדפן."""
    ui.launch()


if __name__ == "__main__":
    main()
