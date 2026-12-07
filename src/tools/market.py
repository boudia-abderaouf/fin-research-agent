import duckdb
import json
import threading
import math
from pathlib import Path

from strands import tool, ToolContext


DATADIR = Path(__file__).resolve().parents[2] / "data"
MARKET_DBPATH = DATADIR / "market.duckdb"

FUNDAMENTALS_PATH = DATADIR / "market" / "fundamentals.csv"
PRICES_PATH = DATADIR / "market" / "prices.csv"


class MarketTool:
    def __init__(
        self,
        db_path: Path = MARKET_DBPATH,
        max_rows: int = 100,
        timeout_seconds: float = 5.0,
    ):
        if max_rows <= 0:
            raise ValueError("max_row must be positive")
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("timeout_second must be positive and finite")
        self.db_path = db_path
        self.max_rows = max_rows
        self.timeout_seconds = timeout_seconds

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
        Execute a read-only SQL query against the
        financial market database.

        Args:
            query: A single SQL SELECT statement.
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
                finally:
                    timer.cancel()
                    timer.join()
        except ValueError as e:
            return self._error_response(
                error_type="validation_error",
                message=str(e),
                suggestion="Use exactly one SELECT statement. Review the query.",
                available_columns=self.get_schema(),
            )
        except duckdb.ParserException as e:
            return self._error_response(
                error_type="syntax_error",
                message=str(e),
                suggestion="Check SQL syntax and use valid DuckDB SQL. Review the query.",
                available_columns=self.get_schema(),
            )
        except duckdb.BinderException as e:
            return self._error_response(
                error_type="binder_error",
                message=str(e),
                suggestion="Check available columns, functions and data types. Review the query.",
                available_columns=self.get_schema(),
            )
        except duckdb.CatalogException as e:
            return self._error_response(
                error_type="catalog_error",
                message=str(e),
                suggestion="Use existing tables: prices or fundamentals. Review the query.",
                available_columns=self.get_schema(),
            )
        except duckdb.InterruptException as e:
            return self._error_response(
                error_type="timeout",
                message=str(e),
                suggestion="Reduce the date range, filter tickers or simplify joins. Review the query.",
                available_columns=self.get_schema(),
            )
        except duckdb.PermissionException as e:
            return self._error_response(
                error_type="permission_error",
                message=str(e),
                suggestion="Query the existing database tables only.",
                available_columns=self.get_schema(),
            )
        except duckdb.Error as e:
            return self._error_response(
                error_type="database_error",
                message=str(e),
                suggestion="Review the query and database schema. Review the query.",
                available_columns=self.get_schema(),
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


if __name__ == "__main__":
    market = MarketTool(max_rows=5, timeout_seconds=0.5)

    queries = [
        "SELECT * FROM prices LIMIT 3",
        "SELECT * FROM prices LIMIT 6",
        "SELEC * FROM prices",
        "SELECT unknown_column FROM prices",
        "SELECT * FROM unknown_table",
        "DROP TABLE prices",
        "SELECT 1; SELECT 2;",
        "SELECT * FROM read_csv_auto('test.csv')",
        """
        SELECT SUM(SQRT(i))
        FROM range(1000000000) AS t(i)
        """,
        "SELECT * FROM prices LIMIT 2",
    ]

    for query in queries:
        result = market.market_sql_query(query)

        print("Query:", query)
        print(json.dumps(result, indent=4, default=str))
        print("-" * 50)
