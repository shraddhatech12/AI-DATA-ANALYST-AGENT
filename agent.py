
import json

from groq_client import client, MODEL_NAME
from data_tools import (
    inspect_data,
    analyze_data,
    create_chart
)


def ask_agent(df, question):
    """
    AI Data Analyst Agent using Groq function calling.

    Tools:
    1. inspect_data
    2. analyze_data
    3. create_chart
    """

    if df is None or df.empty:
        return {
            "answer": "Please upload a valid dataset first."
        }

    if client is None:
        return {
            "answer": (
                "Groq API key is missing. "
                "Please check GROQ_API_KEY in your .env file."
            )
        }

    column_names = [str(col) for col in df.columns]

    tools = [
        {
            "type": "function",
            "function": {
                "name": "inspect_data",
                "description": (
                    "Inspect the dataset, its columns, data types, "
                    "row count, missing values and basic information."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "question": {
                            "type": "string",
                            "description": "Information to inspect."
                        }
                    },
                    "required": ["question"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "analyze_data",
                "description": (
                    "Analyze the dataset to calculate statistics, "
                    "averages, totals, comparisons and trends."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "question": {
                            "type": "string",
                            "description": "The analysis to perform."
                        }
                    },
                    "required": ["question"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "create_chart",
                "description": (
                    "Create a chart using the uploaded dataset. "
                    "Use actual dataset column names. "
                    "Supported chart types are bar, line, pie, "
                    "scatter and histogram."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "chart_type": {
                            "type": "string",
                            "enum": [
                                "bar",
                                "line",
                                "pie",
                                "scatter",
                                "histogram"
                            ],
                            "description": "Type of chart to create."
                        },
                        "x_column": {
                            "type": "string",
                            "description": "X-axis column name."
                        },
                        "y_column": {
                            "type": "string",
                            "description": "Y-axis column name."
                        },
                        "question": {
                            "type": "string",
                            "description": "What the chart should show."
                        }
                    },
                    "required": []
                }
            }
        }
    ]

    messages = [
        {
            "role": "system",
            "content": (
                "You are an AI Data Analyst Agent. "
                "Answer users using the uploaded dataset. "
                "Use inspect_data for dataset structure and missing "
                "values. Use analyze_data for calculations and "
                "insights. Use create_chart when a user requests a "
                "visualization. Only use column names that exist "
                "in the dataset. Never invent analysis results. "
                "Explain results in simple language. "
                "For charts, provide chart_type, x_column and "
                "y_column when appropriate."
            )
        },
        {
            "role": "user",
            "content": (
                f"Dataset columns: {column_names}\n"
                f"User question: {question}"
            )
        }
    ]

    try:
        # Allow multiple tool calls if needed.
        for _ in range(5):
            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=messages,
                tools=tools,
                tool_choice="auto",
                temperature=0.2
            )

            message = response.choices[0].message

            # The model has finished answering.
            if not message.tool_calls:
                return {
                    "answer": message.content
                    or "No response was generated."
                }

            # Preserve the assistant's tool-call message.
            messages.append(
                message.model_dump(exclude_none=True)
            )

            for tool_call in message.tool_calls:
                tool_name = tool_call.function.name

                try:
                    args = json.loads(
                        tool_call.function.arguments or "{}"
                    )
                except (json.JSONDecodeError, TypeError):
                    args = {}

                tool_question = (
                    args.get("question") or question
                )

                # ---------------- TOOL 1 ----------------
                if tool_name == "inspect_data":
                    result = inspect_data(df)

                # ---------------- TOOL 2 ----------------
                elif tool_name == "analyze_data":
                    result = analyze_data(
                        df,
                        tool_question
                    )

                # ---------------- TOOL 3 ----------------
                elif tool_name == "create_chart":
                    chart_type = args.get(
                        "chart_type", "bar"
                    )

                    x_column = args.get("x_column")
                    y_column = args.get("y_column")

                    # Select sensible defaults when columns
                    # are not provided by the model.
                    if not x_column and column_names:
                        x_column = column_names[0]

                    numeric_columns = [
                        str(col)
                        for col in df.select_dtypes(
                            include="number"
                        ).columns
                    ]

                    if not y_column:
                        if numeric_columns:
                            y_column = numeric_columns[0]
                        elif len(column_names) > 1:
                            y_column = column_names[1]

                    # Validate selected columns.
                    if not column_names:
                        result = "The dataset has no columns."

                    elif not x_column or not y_column:
                        result = (
                            "Unable to select suitable chart columns. "
                            "Please specify the x-axis and y-axis."
                        )

                    elif x_column not in column_names:
                        result = (
                            f"Invalid x-axis column: {x_column}. "
                            f"Available columns: {column_names}"
                        )

                    elif y_column not in column_names:
                        result = (
                            f"Invalid y-axis column: {y_column}. "
                            f"Available columns: {column_names}"
                        )

                    elif chart_type not in {
                        "bar", "line", "pie",
                        "scatter", "histogram"
                    }:
                        result = (
                            f"Unsupported chart type: {chart_type}"
                        )

                    else:
                        # IMPORTANT:
                        # Your data_tools.py function expects
                        # all four arguments.
                        result = create_chart(
                            df,
                            chart_type,
                            x_column,
                            y_column
                        )

                    # Convert successful chart output into a
                    # structured response for the frontend.
                    if (
                        isinstance(result, str)
                        and "Chart created successfully:" in result
                    ):
                        chart_url = result.split(
                            "Chart created successfully:", 1
                        )[1].strip()

                        result = {
                            "message": "Chart created successfully.",
                            "chart_url": chart_url
                        }

                else:
                    result = (
                        f"Unknown tool requested: {tool_name}"
                    )

                # Send the tool result back to Groq.
                if isinstance(result, (dict, list)):
                    tool_content = json.dumps(
                        result,
                        ensure_ascii=False,
                        default=str
                    )
                else:
                    tool_content = str(result)

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": tool_content
                })

        return {
            "answer": (
                "The request required too many tool calls. "
                "Please ask a more specific question."
            )
        }

    except Exception as error:
        print("AGENT ERROR:", repr(error))

        return {
            "answer": (
                f"Unable to analyze your question: {str(error)}"
            )
        }
