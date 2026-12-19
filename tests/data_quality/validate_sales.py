"""Profile historical sales and validate the daily SQLite batch."""

import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ["GE_USAGE_STATS"] = "false"

import great_expectations as gx
import pandas as pd
from great_expectations.core import ExpectationConfiguration, ExpectationSuite

from export_docs import export_page

ROOT = Path(__file__).resolve().parent
HISTORY = ROOT / "historical_sales.csv"
WAREHOUSE = ROOT / "sales_warehouse.db"
REPORTS = ROOT / "reports"
KL_THRESHOLD = 0.1
EMAIL_REGEX = r"^[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+$"


def daily_suite(profile):
    # Reuse structural checks, not exact statistics of a single CSV batch.
    suite = ExpectationSuite(expectation_suite_name="daily_sales")
    for rule in profile.expectations:
        if rule.expectation_type in {
            "expect_table_columns_to_match_set",
            "expect_column_values_to_not_be_null",
            "expect_column_values_to_be_in_set",
        }:
            suite.add_expectation(rule)

    def add(name, column, **kwargs):
        suite.add_expectation(ExpectationConfiguration(
            expectation_type=name, kwargs={"column": column, **kwargs}
        ))

    add("expect_column_values_to_be_unique", "transaction_id")
    add("expect_column_values_to_not_be_null", "amount")
    add("expect_column_values_to_be_between", "amount", min_value=0, strict_min=True)
    add("expect_column_values_to_match_regex", "user_email", regex=EMAIL_REGEX)

    weights = pd.read_csv(HISTORY)["category"].value_counts(normalize=True).sort_index()
    add(
        "expect_column_kl_divergence_to_be_less_than",
        "category",
        partition_object={"values": weights.index.tolist(), "weights": weights.tolist()},
        threshold=KL_THRESHOLD,
    )
    return suite


def validate(context):
    history = context.sources.add_pandas_filesystem("history", base_directory=str(ROOT))
    reference = history.add_csv_asset("reference_data", batching_regex=r"historical_sales\.csv")
    assistant = context.assistants.onboarding.run(batch_request=reference.build_batch_request())
    profile = assistant.get_expectation_suite(expectation_suite_name="reference_data")
    context.add_or_update_expectation_suite(expectation_suite=profile)
    context.build_data_docs()
    gx_root = Path(context.root_directory)
    site = gx_root / "uncommitted/data_docs/local_site"
    REPORTS.mkdir(exist_ok=True)
    shutil.copyfile(gx_root / "expectations/reference_data.json", REPORTS / "reference_data.json")
    print(f"Data Assistant: {len(profile.expectations)} expectations")
    export_page(site / "expectations/reference_data.html", REPORTS / "reference_data.html")

    sql = context.sources.add_sql("warehouse", connection_string=f"sqlite:///{WAREHOUSE}")
    daily = sql.add_table_asset("daily_sales", table_name="daily_sales")
    suite = daily_suite(profile)
    context.add_or_update_expectation_suite(expectation_suite=suite)
    checkpoint = context.add_or_update_checkpoint(
        name="daily_sales_check",
        validations=[{
            "batch_request": daily.build_batch_request(),
            "expectation_suite_name": suite.expectation_suite_name,
        }],
    )
    run = checkpoint.run()
    result = next(iter(run.run_results.values()))["validation_result"]
    print("Checkpoint:", "PASSED" if run.success else "FAILED", result.statistics)
    for check in result.results:
        if check.exception_info["raised_exception"]:
            raise RuntimeError(check.exception_info["exception_message"])
        cfg = check.expectation_config
        print(cfg.expectation_type, cfg.kwargs.get("column"), check.success,
              check.result.get("unexpected_count", check.result.get("observed_value")))

    drift = next(
        check for check in result.results
        if check.expectation_config.expectation_type == "expect_column_kl_divergence_to_be_less_than"
    )
    (validation_page,) = (site / "validations/daily_sales").rglob("*.html")
    export_page(validation_page, REPORTS / "daily_sales.html", drift.result)


if __name__ == "__main__":
    if not HISTORY.is_file() or not WAREHOUSE.is_file():
        raise SystemExit("Сначала запустите generate_data.py из tests/data_quality.")
    with TemporaryDirectory() as tmp:
        validate(gx.get_context(project_root_dir=tmp))
