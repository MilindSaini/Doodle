"""Offline preview using the example in PROJECT_CONTEXT.md. No desktop access."""
from .core import Recall


def main():
    times = iter(("10:00", "10:04", "10:08"))
    demo = Recall(lambda: f"2026-12-16T{next(times)}:00+05:30")
    demo.step("titles")
    demo.step("focus", "VS Code", "Login.java", 1, 2)
    demo.step("mark")
    demo.step("focus", "Firefox", "OAuth callback documentation", 2, 1)
    demo.step("focus", "Firefox", "Cricket highlights", 2, 1)
    view = demo.step("recall")
    print("Where was I?   •   Simulated events")
    mark = view["mark"]
    print(f'You marked {mark["app"]} “{mark["title"]}” · last observed at {mark["at"][11:16]}.')
    for key, label in [("current", "Now"), ("previous", "Before"), ("mark", "Marked work")]:
        row = view[key]
        print(f'{label:>12}   {row["at"][11:16]}  {row["app"]} “{row["title"]}”'
              f' · Display {row["monitor"]} · Workspace {row["workspace"]}')
    previous = demo.step("unmark")["previous"]
    print(f'After removing the marker, the earlier observation is {previous["app"]} '
          f'“{previous["title"]}” at {previous["at"][11:16]}.')
    demo.step("off")
    print("Paused · memory cleared")


if __name__ == "__main__":
    main()
