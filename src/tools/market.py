import json
import math
import threading
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import duckdb
import numpy as np
from strands import tool

DATADIR = Path(__file__).resolve().parents[2] / "data"
MARKET_DBPATH = DATADIR / "market.duckdb"

FUNDAMENTALS_PATH = DATADIR / "market" / "fundamentals.csv"
PRICES_PATH = DATADIR / "market" / "prices.csv"

TEMPORAL_GUIDELINES = """
Temporal filtering rules:

- Fiscal years do not necessarily end on December 31.
  Filter fiscal years using YEAR(fiscal_year_end).

- For full calendar-year questions, filter using
  YEAR(date) or an equivalent date range.

- Never replace an entire year with a single
  end-of-year date.

- When joining prices and fundamentals, apply
  the requested year filter to each relevant table.

- Distinguish fiscal_year_end (accounting period)
  from filing_date (public availability date).
"""

def get_tool_description(
    base_description: str,
    version: str = "v1"
) -> str:

    if version == "v1":
        return base_description

    if version == "v2":
        return (
            base_description
            + "\n\n"
            + TEMPORAL_GUIDELINES
        )

    raise ValueError(
        f"Unsupported tool version: {version}"
    )

class MarketTool:
    def __init__(
        self,
        db_path: Path = MARKET_DBPATH,
        max_rows: int = 100,
        timeout_seconds: float = 5.0,
        version: str = "v1",
    ):
        if max_rows <= 0:
            raise ValueError("max_row must be positive")
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("timeout_second must be positive and finite")
        
        if version not in ("v1", "v2"):
           raise ValueError(f"Unknown tool version: {version}")
        self.db_path = db_path
        self.max_rows = max_rows
        self.timeout_seconds = timeout_seconds
        self.version = version
        self.get_schema = self.get_schema()

    def _connect(self) -> duckdb.DuckDBPyConnection:
        return duckdb.connect(
            str(self.db_path),
            read_only=True,
            config={"enable_external_access": "false", "lock_configuration": "true"},
        )

    def get_schema(self):
        with self._connect() as con:
            rows = con.execute("""
                SELECT 
                    table_name, 
                    column_name, 
                    data_type
                FROM information_schema.columns
                WHERE table_schema = 'main'
                    AND table_name IN ('prices', 'fundamentals')
                ORDER BY table_name, ordinal_position;
                """).fetchall()
            schema = {}
            for table_name, column_name, data_type in rows:
                schema.setdefault(table_name, {})[column_name] = data_type

        return schema

    def _validate_query(self, con: duckdb.DuckDBPyConnection, query: str):
        # 1. Analyser les instructions SQL
        statements = con.extract_statements(query)
        # 2. Vérifier qu'il existe exactement une instruction
        # Sinon, raise ValueError
        if len(statements) != 1:
            raise ValueError("EXACTLY ONE QUERY IS ALLOWED")

        # 3. Récupérer la première instruction
        statement = statements[0]
        if statement.type != duckdb.StatementType.SELECT:
            raise ValueError(
                f"Only SELECT statements are allowed. Received: {statement.type}"
            )

    @tool
    def market_sql_query(self, query: str) -> dict:
        """
        Query historical stock prices and company financial
        fundamentals using read-only DuckDB SQL.

        Use this tool for:
        - Historical stock prices.
        - Trading volume analysis.
        - Company financial fundamentals.
        - Financial comparisons across companies.
        - Aggregations and joins between market datasets.

        Constraints:
        - Only one SELECT statement is allowed.
        - External files cannot be accessed.
        - Large results may be truncated.
        - Expensive queries may be interrupted.

        Args:
            query: A single valid DuckDB SELECT statement.
        """

        try:
            with self._connect() as con:
                # 1. Validate
                self._validate_query(con, query)
                timer = threading.Timer(self.timeout_seconds, con.interrupt)
                timer.start()
                try:
                    # 2. Execute
                    cursor = con.execute(query)

                    # 3. Extract columns
                    columns = [col[0] for col in cursor.description]

                    # 4. Fetch rows

                    rows = cursor.fetchmany(self.max_rows + 1)
                    # 5. Detect truncation

                    # 6. Apply row limit
                    truncated = len(rows) > self.max_rows
                    rows = rows[: self.max_rows]
                    rows = self._serialize_rows(rows)
                finally:
                    timer.cancel()
                    timer.join()
        except ValueError as e:
            return self._error_response(
                error_type="validation_error",
                message=str(e),
                suggestion="Use exactly one SELECT statement. Review the query.",
                available_columns=self.get_schema,
            )
        except duckdb.ParserException as e:
            return self._error_response(
                error_type="syntax_error",
                message=str(e),
                suggestion="Check SQL syntax and use valid DuckDB SQL. Review the query.",
            )
        except duckdb.BinderException as e:
            return self._error_response(
                error_type="binder_error",
                message=str(e),
                suggestion="Check available columns, functions and data types. Review the query.",
                available_columns=self.get_schema,
            )
        except duckdb.CatalogException as e:
            return self._error_response(
                error_type="catalog_error",
                message=str(e),
                suggestion="Use existing tables: prices or fundamentals. Review the query.",
                available_columns=self.get_schema,
            )
        except duckdb.InterruptException as e:
            return self._error_response(
                error_type="timeout",
                message=str(e),
                suggestion="Reduce the date range, filter tickers or simplify joins. Review the query.",
            )
        except duckdb.PermissionException as e:
            return self._error_response(
                error_type="permission_error",
                message=str(e),
                suggestion="Query the existing database tables only.",
            )
        except duckdb.Error as e:
            return self._error_response(
                error_type="database_error",
                message=str(e),
                suggestion="Review the query and database schema. Review the query.",
                available_columns=self.get_schema,
            )

        # 7. Actionable message
        if truncated:
            message = (
                f"Results truncated to {self.max_rows} rows. "
                "Refine your query using WHERE, aggregation or LIMIT."
            )
        else:
            message = "All results returned."

            # 8. Build response
        return {
            "status": "success",
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
            "truncated": truncated,
            "max_rows": self.max_rows,
            "message": message,
        }

    def _error_response(
        self,
        error_type: str,
        message: str,
        suggestion: str,
        available_columns: dict | None = None,
    ):

        return {
            "status": "error",
            "error_type": error_type,
            "message": message,
            "suggestion": suggestion,
            "available_columns": available_columns,
        }

    def format_schema(self):
        lines: list = ["Available database tables:"]
        for table, columns in self.get_schema.items():
            lines.append(f"{table} :")
            for col, data_type in columns.items():
                lines.append(f"- {col}: {data_type}")

        return ("\n").join(lines)

    def get_business_context(self) -> str:

        return """
            Business semantics:

            Table prices:
            - ticker is the stock market symbol.
            - date is the trading date.
            - close_price is the closing price.
            - adj_close is the adjusted closing price.
            - Prefer adj_close for historical return calculations
                when appropriate.
            - volume represents the number of shares traded.

            Table fundamentals:
            - revenue is company revenue.
            - net_income is company net profit.
            - operating_income is operating profit.
            - fiscal_year_end is the end of the fiscal year.
            - filing_date is the financial report filing date.

            Relationships:
            - Join prices and fundamentals using ticker.

            Financial definitions:
            - Net profit margin = net_income / revenue.
            - Operating margin = operating_income / revenue.
            - Multiply ratios by 100 to express percentages.
            - Handle division by zero using NULLIF.
            
            
            Temporal join rules:

            - Use ticker to relate prices and fundamentals.
            - For historical financial analysis, use ASOF LEFT JOIN
              to retrieve the latest available financial report.
            - Use prices.date >= fundamentals.filing_date.
            - Do not use fiscal_year_end as the information
              availability date.
            - Never use financial reports filed after the
              observation date.
            - Missing historical fundamentals should remain NULL.
            - Avoid look-ahead bias.
            
            """

    def build_tool(self):

        sql_tool = self.market_sql_query

        spec = sql_tool.tool_spec.copy()

        spec["description"] += "\n\n" + self.format_schema()
        spec["description"] += "\n\n" + self.get_business_context()

        spec["description"] = get_tool_description(
        base_description=spec["description"],
        version=self.version
        )
        sql_tool.tool_spec = spec

        return sql_tool
    def _serialize_value(self, value):
        if isinstance(value, (date, datetime)):
            return value.isoformat()

        if isinstance(value, Decimal):
            if not value.is_finite():
                return None
            return str(value)

        if isinstance(value, float):
            if not math.isfinite(value):
                return None
            return value

        return value

    def _serialize_rows(self, rows):
        return [[self._serialize_value(value) for value in row] for row in rows]


if __name__ == "__main__":
    market = MarketTool()

    result = market.market_sql_query("""
        SELECT ticker, date, close_price
        FROM prices
        WHERE ticker = 'AAPL'
        ORDER BY date
        LIMIT 3
    """)

    print(json.dumps(result, indent=4, allow_nan=False))
# if __name__ == "__main__":
#     market = MarketTool()

#     query= """
#         SELECT COUNT(*) AS total_rows
#         FROM prices p
#         ASOF LEFT JOIN fundamentals f
#         ON p.ticker = f.ticker
#         AND p.date >= f.filing_date;
#         """
#     result = market.market_sql_query(query)
#     print(f"query : {query}")
#     print(f"Result \n {json.dumps(result, indent=4, default=str)}")
#     print("_"*140)
# if __name__ == "__main__":

#     market = MarketTool()
#     sql_tool = market.market_sql_query

#     sql_tool = market.build_tool()

#     assert market.format_schema() in sql_tool.tool_spec["description"]
#     print("Schema injection successful!")
#     assert market.get_business_context() in sql_tool.tool_spec["description"]
#     print("Context  injection successful!")


#     print(json.dumps(sql_tool.tool_spec, indent=4))

# if __name__ == "__main__":
#     market = MarketTool(max_rows=5, timeout_seconds=0.5)

#     queries = [
#         "SELECT * FROM prices LIMIT 3",
#         "SELECT * FROM prices LIMIT 6",
#         "SELEC * FROM prices",
#         "SELECT unknown_column FROM prices",
#         "SELECT * FROM unknown_table",
#         "DROP TABLE prices",
#         "SELECT 1; SELECT 2;",
#         "SELECT * FROM read_csv_auto('test.csv')",
#         """
#         SELECT SUM(SQRT(i))
#         FROM range(1000000000) AS t(i)
#         """,
#         "SELECT * FROM prices LIMIT 2",
#     ]

#     for query in queries:
#         result = market.market_sql_query(query)

#         print("Query:", query)
#         print(json.dumps(result, indent=4, default=str))
#         print("-" * 50)


# if __name__ == "__main__":

#     market = MarketTool(
#             max_rows=5,
#             timeout_seconds= 0.5
#             )

#     queries = [
#         "SELECT * FROM prices LIMIT 3",
#         "SELECT * FROM prices LIMIT 5",
#         "SELECT * FROM prices LIMIT 6",
#         "SELECT * FROM prices",
#         "SELECT * FROM prices WHERE 1 = 0",

#     ]

#     for query in queries:

#         result = market.market_sql_query(query)

#         print(query)
#         print("Row count:", result["row_count"])
#         print("Truncated:", result["truncated"])
#         print("-" * 40)

# if __name__ == "__main__":

#     market = MarketTool()

#     result = market.market_sql_query("""
#         SELECT ticker, close
#         FROM prices
#         WHERE ticker = 'AAPL'
#         ORDER BY date DESC
#         LIMIT 3
#     """)

#     print(json.dumps(result, indent=4, default=str))
# if __name__ == "__main__":

#     market = MarketTool()
#     with market._connect() as con:
#         cursor = con.execute("""
#             SELECT ticker, close
#             FROM prices
#             LIMIT 3
#         """).fetchall()
#         # print(cursor.description)
#         columns = [column[0] for column in cursor.description]
#         print(columns)
#     queries = [
#         "SELECT * FROM prices",
#         "DROP TABLE prices",
#         "SELECT 1; DROP TABLE prices;",
#         "DELETE FROM fundamentals",
#         "",
#         """
#         WITH cte AS (
#             SELECT * FROM prices
#         )
#         SELECT * FROM cte
#         """,
#         "SELEC * FROM prices"
#     ]

#     with market._connect() as con:

#         for query in queries:

#             try:
#                 market._validate_query(con, query)
#                 print(f"VALID: {query}")

#             except (ValueError, duckdb.Error) as e:
#                 print(f"INVALID: {query}")
#                 print(f"Reason: {e}")


# if __name__ == "__main__":
#     market = MarketTool()
#     with market._connect() as con:
#         statements = con.extract_statements("""
#             SELECT * FROM prices;
#             DROP TABLE prices
#             """
#             )
#         print(len(statements))
#         for statement in statements:
#             print(statement.type)
# statements = con.extract_statements(
# "SELECT * FROM prices"
# )

# print(statements)
# print(type(statements))
# print(len(statements))
# if __name__ == "__main__":
#     market = MarketTool()

#     schema = market.get_schema()

#     print(json.dumps(schema, indent=4))
#     market = MarketTool()

#     with market._connect() as con:
#         try:
#             result = con.execute("""
#                 SELECT *
#                 FROM information_schema.columns
#                 LIMIT 5
#             """).fetchdf()
#             print(result)
#         except duckdb.Error as e:
#             print(e)

#         # Test 1 : lecture autorisée
#         print("TEST 1 - Read")

#         result = con.execute("""
#             SELECT COUNT(*) FROM prices
#         """).fetchall()

#         print(result)

#         # Test 2 : accès externe interdit
#         print("\nTEST 2 - External access")

#         try:
#             con.execute("""
#                 SELECT *
#                 FROM read_csv_auto(?)
#                 LIMIT 2
#             """, [
#                 str(DATADIR / "market" / "fundamentals.csv")
#             ]).fetchall()

#         except duckdb.Error as e:
#             print(e)

#         # Test 3 : suppression interdite
#         print("\nTEST 3 - Read only")

#         try:
#             con.execute("DROP TABLE prices")

#         except duckdb.Error as e:
#             print(e)

#         # Test 4 : modification de la configuration
#         print("\nTEST 4 - Configuration lock")

#         try:
#             con.execute("""
#                 SET enable_external_access = true
#             """)
#         except duckdb.Error as e:
#             print(e)
