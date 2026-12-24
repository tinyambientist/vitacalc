"""Send valid, invalid and failing requests to VitaCalc, to fill the dashboard.

Example: python3 scripts/generate_traffic.py --duration 60 --rate 5
"""

import argparse
import random
import time
import urllib.error
import urllib.request
from collections import Counter


def random_path(error_share: float) -> str:
    """Choose the next request: a failure, a client mistake or a valid call."""

    if random.random() < error_share:
        return "/simulate/error"  # 500

    weight = random.randint(50, 110)
    height = random.randint(150, 200)
    age = random.randint(18, 70)
    sex = random.choice(["male", "female"])
    kcal = random.randint(1800, 3200)

    valid = [
        f"/bmi?weight_kg={weight}&height_cm={height}",
        f"/energy?sex={sex}&age={age}&weight_kg={weight}&height_cm={height}&activity=moderate",
        f"/macros?target_kcal={kcal}&weight_kg={weight}&goal=maintain",
    ]
    mistakes = [
        f"/bmi?weight_kg=-5&height_cm={height}",  # out of range: 422
        "/no-such-page",  # unknown path: 404
    ]
    # About one request in ten is a client mistake.
    return random.choice(mistakes if random.random() < 0.1 else valid)


def send(url: str) -> str:
    """Send one GET request and return its status code as text."""

    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return str(response.status)
    except urllib.error.HTTPError as error:
        return str(error.code)  # 4xx and 5xx answers arrive as exceptions
    except OSError:
        return "no answer"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8080")
    parser.add_argument("--duration", type=float, default=60, help="seconds")
    parser.add_argument("--rate", type=float, default=5, help="requests per second")
    parser.add_argument("--error-share", type=float, default=0.1, help="0 to 1")
    args = parser.parse_args()

    results = Counter()
    end = time.monotonic() + args.duration
    while time.monotonic() < end:
        results[send(args.base_url + random_path(args.error_share))] += 1
        time.sleep(1 / args.rate)

    print(f"Sent {sum(results.values())} requests to {args.base_url}")
    for status, count in sorted(results.items()):
        print(f"  {status}: {count}")


if __name__ == "__main__":
    main()
