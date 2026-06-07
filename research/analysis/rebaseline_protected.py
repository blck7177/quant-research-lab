from qrlab_data import load_prices
from engine.integrity import write_baseline, compute_hashes


def main() -> None:
    prices = load_prices()
    write_baseline()
    hashes = compute_hashes()
    print(f"prices_shape={prices.shape}")
    print(f"protected_files={len(hashes)}")


if __name__ == "__main__":
    main()
