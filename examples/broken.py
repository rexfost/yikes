"""broken on purpose, for trying yikes out."""

import json


def average(scores):
    return sum(scores) / len(scores)


def main():
    raw = '{"math": 91, "science": 84, "history": 78}'
    scores = json.loads(raw)
    print("average:", average(scores))


if __name__ == "__main__":
    main()
