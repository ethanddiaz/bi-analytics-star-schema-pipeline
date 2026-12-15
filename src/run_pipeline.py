from src.extract_bronze import extract_180_days_to_bronze
from src.transform_silver import transform_bronze_to_silver
from src.load_gold_dw import load_silver_to_gold_dw


def run_full_medallion_pipeline() -> dict:
    b = extract_180_days_to_bronze(180)
    s = transform_bronze_to_silver()
    g = load_silver_to_gold_dw()
    print("[PIPELINE COMPLETE] Bronze -> Silver -> Gold Star Schema ready.")
    return {"bronze": b, "silver": s, "gold": g}


if __name__ == "__main__":
    run_full_medallion_pipeline()
