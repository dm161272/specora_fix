import argparse

from specora_desktop.client import DEFAULT_URL


def main() -> None:
    parser = argparse.ArgumentParser(description="Specora desktop client")
    parser.add_argument("--url", default=DEFAULT_URL, help="Specora REST server (default: %(default)s)")
    args = parser.parse_args()
    from specora_desktop.app import SpecoraApp  # imported late so --help works without a display

    SpecoraApp(args.url).mainloop()


if __name__ == "__main__":
    main()
