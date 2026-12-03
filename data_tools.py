
import os
import uuid
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


CHART_DIR = os.path.join(
    "static", "charts"
)

os.makedirs(CHART_DIR, exist_ok=True)


def inspect_data(df):
    """Inspect the dataset's structure and quality."""

    info = {
        "rows": len(df),
        "columns": list(df.columns),
        "data_types": {
            str(k): str(v)
            for k, v in df.dtypes.items()
        },
        "missing_values": {
            str(k): int(v)
            for k, v in df.isnull().sum().items()
        },
        "sample_rows": df.head(5).to_dict(
            orient="records"
        )
    }

    return str(info)


def analyze_data(
    df,
    operation,
    column="",
    group_by=""
):
    """Calculate statistics using pandas."""

    if operation == "describe":
        return df.describe(
            include="all"
        ).fillna("").to_string()

    if operation == "missing":
        return df.isnull().sum().to_string()

    if operation == "duplicates":
        return (
            f"Duplicate rows: "
            f"{df.duplicated().sum()}"
        )

    if operation == "top":
        if column not in df.columns:
            return f"Column not found: {column}"

        return df[column].value_counts().head(
            10
        ).to_string()

    if operation in ["sum", "mean", "max", "min"]:
        if column not in df.columns:
            return f"Column not found: {column}"

        if not pd.api.types.is_numeric_dtype(
            df[column]
        ):
            return f"{column} is not numeric."

        if group_by:
            if group_by not in df.columns:
                return f"Column not found: {group_by}"

            if operation == "sum":
                result = df.groupby(
                    group_by
                )[column].sum()

            elif operation == "mean":
                result = df.groupby(
                    group_by
                )[column].mean()

            elif operation == "max":
                result = df.groupby(
                    group_by
                )[column].max()

            else:
                result = df.groupby(
                    group_by
                )[column].min()

            return result.to_string()

        if operation == "sum":
            value = df[column].sum()
        elif operation == "mean":
            value = df[column].mean()
        elif operation == "max":
            value = df[column].max()
        else:
            value = df[column].min()

        return f"{operation} of {column}: {value}"

    return "Unsupported analysis operation."


def create_chart(
    df,
    chart_type,
    x_column,
    y_column
):
    """Create a chart and return its image URL."""

    if x_column not in df.columns:
        return f"Column not found: {x_column}"

    if y_column not in df.columns:
        return f"Column not found: {y_column}"

    chart_type = chart_type.lower()

    if chart_type not in ["bar", "line", "pie"]:
        return "Supported charts: bar, line, pie."

    if chart_type == "pie":
        if not pd.api.types.is_numeric_dtype(
            df[y_column]
        ):
            return "Pie chart values must be numeric."

    if chart_type in ["bar", "line"]:
        if not pd.api.types.is_numeric_dtype(
            df[y_column]
        ):
            return "The Y-axis column must be numeric."

    # Limit the number of displayed categories.
    data = df[[x_column, y_column]].dropna()

    if chart_type == "pie":
        data = data.groupby(
            x_column
        )[y_column].sum().nlargest(8)
    else:
        data = data.head(50)

    if data.empty:
        return "No usable data found for the chart."

    fig, ax = plt.subplots(figsize=(9, 5))

    if chart_type == "bar":
        ax.bar(
            data[x_column].astype(str),
            data[y_column]
        )
    elif chart_type == "line":
        ax.plot(
            data[x_column].astype(str),
            data[y_column],
            marker="o"
        )
    else:
        ax.pie(
            data.values,
            labels=data.index.astype(str),
            autopct="%1.1f%%"
        )

    ax.set_title(
        f"{y_column} by {x_column}"
    )

    if chart_type != "pie":
        ax.set_xlabel(x_column)
        ax.set_ylabel(y_column)
        plt.xticks(rotation=35, ha="right")

    fig.tight_layout()

    filename = f"chart_{uuid.uuid4().hex[:10]}.png"
    filepath = os.path.join(CHART_DIR, filename)

    fig.savefig(filepath, dpi=120)
    plt.close(fig)

    return f"Chart created successfully: /static/charts/{filename}"
