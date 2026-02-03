import csv
from datetime import datetime

input_csv = "history.csv"
output_csv = "../db/results_history.csv"

with open(input_csv, newline="", encoding="utf-8") as infile, \
     open(output_csv, "w", newline="", encoding="utf-8") as outfile:

    reader = csv.DictReader(infile)
    writer = csv.writer(outfile)

    # Write output header
    writer.writerow(["mrn", "date", "result"])

    for row in reader:
        mrn = row["mrn"]

        # Loop through all creatinine_date_X / creatinine_result_X pairs
        i = 0
        while True:
            date_key = f"creatinine_date_{i}"
            result_key = f"creatinine_result_{i}"

            if date_key not in row or result_key not in row:
                break

            date_val = row[date_key].strip()
            result_val = row[result_key].strip()

            if date_val and result_val:
                dt = datetime.strptime(date_val, "%Y-%m-%d %H:%M:%S")
                formatted_date = dt.strftime("%Y%m%d%H%M%S")
                writer.writerow([mrn, formatted_date, result_val])

            i += 1

print("Done. Output written to", output_csv)
