import pandas as pd
import os

def clean_file(input_path: str, output_dir: str) -> str:
    """
    Cleans a CSV or Excel file:
    - Removes duplicates
    - Handles null/empty values
    - Standardizes dates, emails, phone numbers
    Returns the path to the cleaned output file.
    """
    ext = os.path.splitext(input_path)[1].lower()

    # Load file
    if ext == '.csv':
        df = pd.read_csv(input_path, dtype=str)
    elif ext in ['.xlsx', '.xls']:
        df = pd.read_excel(input_path, dtype=str)
    else:
        raise ValueError(f"Unsupported file type: {ext}")

    # Strip whitespace from all values
    df = df.applymap(lambda x: x.strip() if isinstance(x, str) else x)

    # Handle nulls — replace empty/null/N/A with NaN then fill
    null_values = ['', 'null', 'NULL', 'N/A', 'n/a', 'NA', 'none', 'None']
    df.replace(null_values, pd.NA, inplace=True)
    df.fillna('N/A', inplace=True)

    # Remove duplicate rows
    df.drop_duplicates(inplace=True)

    # Standardize column-specific formats
    for col in df.columns:
        col_lower = col.lower()

        # Standardize emails → lowercase
        if 'email' in col_lower:
            df[col] = df[col].apply(
                lambda x: x.lower() if x != 'N/A' else x
            )

        # Standardize phone numbers → digits only with +
        if any(k in col_lower for k in ['phone', 'mobile', 'contact']):
            df[col] = df[col].apply(standardize_phone)

        # Standardize dates → DD/MM/YYYY
        if any(k in col_lower for k in ['date', 'dob', 'created', 'updated']):
            df[col] = df[col].apply(standardize_date)

    # Save output
    filename = os.path.basename(input_path)
    out_filename = f"cleaned_{filename.rsplit('.', 1)[0]}.csv"
    out_path = os.path.join(output_dir, out_filename)
    os.makedirs(output_dir, exist_ok=True)
    df.to_csv(out_path, index=False)

    return out_path


def standardize_phone(val: str) -> str:
    if val == 'N/A':
        return val
    digits = ''.join(filter(str.isdigit, val))
    return f"+{digits}" if digits else 'N/A'


def standardize_date(val: str) -> str:
    if val == 'N/A':
        return val
    formats = ['%Y-%m-%d', '%m/%d/%Y', '%d-%m-%Y', '%Y/%m/%d', '%d.%m.%Y']
    for fmt in formats:
        try:
            from datetime import datetime
            return datetime.strptime(val, fmt).strftime('%d/%m/%Y')
        except ValueError:
            continue
    return val  # return as-is if no format matched