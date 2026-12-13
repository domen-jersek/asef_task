from time import perf_counter

from agent import answer_text
from hash_tools import apply_hashes
from model import MODEL


TESTS = [
    (
        "Hash: basic instruction",
        "Take coffee, apply SHA-512 first and MD5 second. "
        "Return only the digest.",
        apply_hashes("coffee", ["sha512", "md5"]),
    ),
    (
        "Hash: dependent operations",
        "Take the word coffee, hash it with MD5, then hash "
        "that result with SHA-512. Return only the final digest.",
        apply_hashes("coffee", ["md5", "sha512"]),
    ),
    (
        "Hash: six operations",
        "Hash the string 'hello' using MD5, SHA-512, MD5, "
        "SHA-512, MD5 and SHA-512 in that order. "
        "Return only the digest.",
        apply_hashes(
            "hello",
            ["md5", "sha512", "md5", "sha512", "md5", "sha512"],
        ),
    ),
    (
        "Math: rectangle perimeter",
        "A rectangle is 9 cm long and 4 cm wide. "
        "What is its perimeter? Answer with digits only.",
        "26",
    ),
]


def run_tests():
    passed = 0

    print(f"Testing model: {MODEL}")

    for name, prompt, expected in TESTS:

        print("\n" + "=" * 50)
        print(f"TEST: {name}")
        print(f"Prompt: {prompt}")

        start_time = perf_counter()

        try:
            answer = answer_text(prompt)
            correct = answer == expected

            print(f"\nAnswer:   {answer}")
            print(f"Expected: {expected}")

        except Exception as error:
            correct = False
            print(f"Error: {error}")

        duration = perf_counter() - start_time

        if correct:
            passed += 1
            print("Result: PASS")
        else:
            print("Result: FAIL")

        print(f"Time: {duration:.2f} seconds")

    print("\n" + "=" * 50)
    print(f"FINAL SCORE: {passed}/{len(TESTS)}")

    return passed == len(TESTS)


if __name__ == "__main__":
    success = run_tests()
    raise SystemExit(0 if success else 1)
