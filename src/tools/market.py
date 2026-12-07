import duckdb
import json
from pathlib import Path

from strands import tool, ToolContext



DATADIR = Path(__file__).resolve().parents[2] / "data"
MARKET_DBPATH = DATADIR / "market.duckdb"

FUNDAMENTALS_PATH = DATADIR / "market" / "fundamentals.csv"
PRICES_PATH = DATADIR / "market" / "prices.csv"




class MarketTool:
    def __init__(self, db_path: Path = MARKET_DBPATH):
        self.db_path = db_path
        
    def _connect(self)-> duckdb.DuckDBPyConnection:
        return duckdb.connect(str(self.db_path), 
                              read_only=True,
                              config={
                                "enable_external_access" :"false",
                                "lock_configuration": "true"
                                }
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
                """
            ).fetchall()
            schema = {}
            for table_name, column_name, data_type in rows:
                schema.setdefault(table_name, {})[column_name] = data_type

        return schema
    def _validate_query(
        self, 
        con: duckdb.DuckDBPyConnection, 
        query: str):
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
                    f"Only SELECT statements are allowed. "
                    f"Received: {statement.type}"
                )
    @tool
    def market_sql_query(self, query: str) -> dict:
        """
        Execute a read-only SQL query against the
        financial market database.

        Args:
            query: A single SQL SELECT statement.
        """

        # 1. Ouvrir une connexion sécurisée
        with self._connect() as con:
        # 2. Valider la requête avec _validate_query()
            try:
                self._validate_query(con, query)
                print("Valid query")
            except (ValueError, duckdb.Error) as e :
                print(f"INVALID {query}")
                print(f"Reason : {e}")
        # 3. Exécuter la requête
            cursor = con.execute(query)
        # 4. Récupérer les noms des colonnes
            columns = [col[0] for col in cursor.description]
        # 5. Récupérer les lignes
            rows = cursor.fetchall()
        # 6. Retourner un dictionnaire contenant :
        #    columns, rows, row_count
            row_count = len(rows)
        return {"columns" : columns,
                "rows": rows,
                "row_count": row_count}
    
if __name__ == "__main__":

    market = MarketTool()

    result = market.market_sql_query("""
        SELECT ticker, close
        FROM prices
        WHERE ticker = 'AAPL'
        ORDER BY date DESC
        LIMIT 3
    """)

    print(json.dumps(result, indent=4, default=str))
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
