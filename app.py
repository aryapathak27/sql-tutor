import sqlite3

import pandas as pd
import streamlit as st

from upload_database import import_table, quote_identifier

import json
import os
from pathlib import Path

from dotenv import load_dotenv
from groq import APIError, Groq
from query_runner import extract_sql, run_readonly_query
from demo_database import build_demo_database
load_dotenv(Path(__file__).with_name(".env"))


st.set_page_config(page_title="SQL Tutor", page_icon="📘", layout="wide")


def choose_column_types(preview, source_key):
    """Return the SQL type selected for each column."""
    column_types = {}

    with st.expander("Column types"):
        for position, column in enumerate(preview.columns):
            column_types[column] = st.selectbox(
                label=str(column),
                options=["TEXT", "INTEGER", "REAL"],
                key=f"sql_type_{source_key}_{position}",
            )

    return column_types

from lesson_loader import load_lessons
from lesson_retrieval import rank_lessons
from lesson_embeddings import MODEL_NAME, embed_lessons


@st.cache_resource
def get_embedding_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME)


@st.cache_data
def get_lesson_vectors(lessons):
    return embed_lessons(get_embedding_model(), lessons)

def generate_sql_answer(context):
    api_key = os.getenv("GROQ_API_KEY")
    model = os.getenv("GROQ_MODEL")

    if not api_key or not model:
        raise ValueError("Set GROQ_API_KEY and GROQ_MODEL in your .env file.")

    instructions = (
        "You are a SQL tutor for beginners using SQLite. "
        "Answer the question using the supplied table and column names. "
        "Use confirmed relationships for joins. Adapt the retrieved lesson "
        "to the question. If the table choice or relationship is unclear, "
        "ask one clarifying question. Otherwise, return one read-only SELECT "
        "query in a fenced SQL code block and briefly explain it."
    )

    client = Groq(api_key=api_key)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": instructions},
            {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
        ],
    )

    answer = response.choices[0].message.content
    if not answer or not answer.strip():
        raise ValueError("Groq returned an empty answer. Please try again.")

    return answer.strip()

def use_example():
    st.session_state["practice_question"] = st.session_state["example"] or ""


def show_relationship_selector(columns_by_table):
    """Let the student confirm matching columns from two imported tables."""
    if len(columns_by_table) < 2:
        return

    with st.expander("Confirm table relationships"):
        first_table = st.selectbox(
            "First table",
            options=list(columns_by_table),
            key="join_first_table",
        )
        first_column = st.selectbox(
            "Column in first table",
            options=columns_by_table[first_table],
            key=f"join_first_column_{first_table}",
        )

        other_tables = [name for name in columns_by_table if name != first_table]
        related_table = st.selectbox(
            "Related table",
            options=other_tables,
            key=f"join_related_table_{first_table}",
        )
        related_column = st.selectbox(
            "Matching column in related table",
            options=columns_by_table[related_table],
            key=f"join_related_column_{related_table}",
        )

        # Store each equality once, even if the tables are selected in reverse.
        relationship = tuple(sorted([
            (first_table, first_column),
            (related_table, related_column),
        ]))

        confirmed_joins = st.session_state.setdefault("confirmed_joins", [])

        if st.button(
            "Confirm relationship",
            disabled=relationship in confirmed_joins,
        ):
            confirmed_joins.append(relationship)
            st.rerun()

        for first, second in confirmed_joins:
            st.code(f"{first[0]}.{first[1]} = {second[0]}.{second[1]}")


st.title("SQL Tutor")
practice, upload = st.tabs(["Practice with demo data", "Upload my data"])


with practice:
    if "demo_db_bytes" not in st.session_state:
        st.session_state["demo_db_bytes"] = build_demo_database()

    demo_db = st.session_state["demo_db_bytes"]

    with st.expander("Explore the practice tables", expanded=True):
        st.markdown("**Customers**")
        columns, rows, _ = run_readonly_query(
            demo_db,
            "SELECT customer_id, name, city FROM customers ORDER BY customer_id",
        )
        st.dataframe(
            pd.DataFrame(rows, columns=columns),
            hide_index=True,
            width="stretch",
        )

        st.markdown("**Orders**")
        columns, rows, _ = run_readonly_query(
            demo_db,
            "SELECT order_id, customer_id, amount FROM orders ORDER BY order_id",
        )
        st.dataframe(
            pd.DataFrame(rows, columns=columns),
            hide_index=True,
            width="stretch",
        )

        st.caption("Each order links to a customer through customer_id.")
    

    st.subheader("Ask a question")

    examples = [
        "Which customers live in Pune?",
        "Which customers have never placed an order?",
        "Who spent more than the average customer?",
    ]

    st.selectbox(
        "Try a practice question",
        options=examples,
        index=None,
        placeholder="Choose an example",
        key="example",
        on_change=use_example,
    )

    st.text_area(
        "Your question",
        key="practice_question",
        placeholder="Ask a question about customers or orders…",
    )

    question = st.session_state.get("practice_question", "").strip()

    if st.session_state.get("last_practice_question") != question:
        st.session_state.pop("practice_answer", None)
        st.session_state["last_practice_question"] = question

    if st.button("Generate SQL", key="generate_practice_sql", disabled=not question):
        st.session_state.pop("practice_answer", None)

        with st.spinner("Preparing your practice answer…"):
            lessons = load_lessons()
            retrieved_lessons = []

            if lessons:
                ranked = rank_lessons(
                    question,
                    get_embedding_model(),
                    lessons,
                    get_lesson_vectors(lessons),
                )
                if ranked:
                    best_lesson, score = ranked[0]
                    retrieved_lessons.append(best_lesson)

            context = {
                "question": question,
                "sql_dialect": "SQLite",
                "tables": {
                    "customers": {
                        "customer_id": "INTEGER",
                        "name": "TEXT",
                        "city": "TEXT",
                    },
                    "orders": {
                        "order_id": "INTEGER",
                        "customer_id": "INTEGER",
                        "amount": "INTEGER",
                    },
                },
                "confirmed_relationships": [
                    {
                        "left_table": "orders",
                        "left_column": "customer_id",
                        "right_table": "customers",
                        "right_column": "customer_id",
                    }
                ],
                "retrieved_lessons": retrieved_lessons,
            }

            try:
                st.session_state["practice_answer"] = generate_sql_answer(context)
            except (APIError, ValueError) as error:
                st.error(f"Could not generate practice SQL: {error}")

    if "practice_answer" in st.session_state:
        st.markdown(st.session_state["practice_answer"])

        practice_sql = extract_sql(st.session_state["practice_answer"])

        if practice_sql and st.button("Run query", key="run_practice_query"):
            try:
                columns, rows, has_more = run_readonly_query(demo_db, practice_sql)
            except sqlite3.Error as error:
                st.error(f"Could not run the practice query: {error}")
            else:
                st.subheader("Query results")
                if rows:
                    result = pd.DataFrame(rows, columns=columns)
                    st.dataframe(result, hide_index=True, width="stretch")
                    if has_more:
                        st.caption("Showing the first 100 rows.")
                else:
                    st.info("The query ran successfully. No rows matched.")


with upload:
    files = st.file_uploader(
        "Choose CSV or Excel files",
        type=["csv", "xls", "xlsx"],
        accept_multiple_files=True,
    )

    table_names = []
    types_by_source = {}
    pending_tables = []
    preview_failed = False

    for file in files:
        st.text(file.name)

        if file.name.lower().endswith(".csv"):
            file_stem = file.name.rsplit(".", 1)[0]
            default_name = "_".join(file_stem.lower().split())

            table_name = st.text_input(
                "SQL table name",
                value=default_name,
                key=f"csv_table_name_{file.file_id}",
            )
            table_names.append(table_name.strip().casefold())

            try:
                file.seek(0)
                preview = pd.read_csv(
                    file,
                    nrows=10,
                    dtype=str,
                    keep_default_na=False,
                )
            except (pd.errors.ParserError, ValueError):
                preview_failed = True
                st.error(
                    "Could not read this CSV. Check that it is a UTF-8, "
                    "comma-separated file with a header row."
                )
            else:
                st.dataframe(preview, hide_index=True, width="stretch")

                source_key = f"csv_{file.file_id}"
                types_by_source[source_key] = choose_column_types(preview, source_key)
                pending_tables.append((file, None, table_name.strip(), source_key))

        elif file.name.lower().endswith((".xls", ".xlsx")):
            try:
                file.seek(0)

                with pd.ExcelFile(file) as workbook:
                    selected_sheets = st.multiselect(
                        "Choose sheets to preview",
                        options=workbook.sheet_names,
                        key=f"sheets_{file.file_id}",
                    )

                    for sheet in selected_sheets:
                        st.text(sheet)
                        default_name = "_".join(sheet.lower().split())

                        table_name = st.text_input(
                            "SQL table name",
                            value=default_name,
                            key=f"table_name_{file.file_id}_{sheet}",
                        )
                        table_names.append(table_name.strip().casefold())

                        preview = workbook.parse(
                            sheet_name=sheet,
                            nrows=10,
                            dtype=str,
                            keep_default_na=False,
                        )
                        st.dataframe(preview, hide_index=True, width="stretch")

                        source_key = f"excel_{file.file_id}_{sheet}"
                        types_by_source[source_key] = choose_column_types(
                            preview, source_key
                        )
                        pending_tables.append(
                            (file, sheet, table_name.strip(), source_key)
                        )

            except (ValueError, OSError, ImportError) as error:
                preview_failed = True
                st.error(f"Could not preview {file.name}: {error}")

    has_blank_name = "" in table_names
    has_duplicate_name = len(table_names) != len(set(table_names))

    if has_blank_name:
        st.warning("Enter a table name for every selected file or sheet.")

    if has_duplicate_name:
        st.warning("Two tables have the same name. Give each table a unique name.")

    ready_to_import = (
        bool(pending_tables)
        and not preview_failed
        and not has_blank_name
        and not has_duplicate_name
    )

    import_clicked = st.button(
        "Import tables",
        disabled=not ready_to_import,
        type="primary",
    )

    if import_clicked:
        db = sqlite3.connect(":memory:")
        imported_counts = {}
        current_source = ""

        try:
            with db:
                db.execute("BEGIN")

                for file, sheet, table_name, source_key in pending_tables:
                    current_source = file.name
                    if sheet is not None:
                        current_source = f"{file.name} / {sheet}"

                    file.seek(0)

                    if sheet is None:
                        frame = pd.read_csv(
                            file, dtype=str, keep_default_na=False
                        )
                    else:
                        frame = pd.read_excel(
                            file,
                            sheet_name=sheet,
                            dtype=str,
                            keep_default_na=False,
                        )

                    import_table(db, table_name, frame, types_by_source[source_key])
                    imported_counts[table_name] = len(frame)

            st.session_state["uploaded_db_bytes"] = db.serialize()
            st.session_state["confirmed_joins"] = []

        except (ValueError, sqlite3.Error, OSError, ImportError) as error:
            st.error(f"Import failed for {current_source}: {error}")
        else:
            st.success("Import complete.")
            for table_name, row_count in imported_counts.items():
                st.text(f"{table_name}: {row_count} rows")
        finally:
            db.close()

    if "uploaded_db_bytes" in st.session_state:
        columns_by_table = {}
        schema_by_table={}

        with st.expander("View imported schema"):
            schema_db = sqlite3.connect(":memory:")

            try:
                schema_db.deserialize(st.session_state["uploaded_db_bytes"])

                tables = schema_db.execute(
                    """
                    SELECT name
                    FROM sqlite_schema
                    WHERE type = 'table'
                    ORDER BY name
                    """
                ).fetchall()

                for (table_name,) in tables:
                    st.text(table_name)

                    columns = pd.read_sql_query(
                        """
                        SELECT name AS column_name, type AS sql_type
                        FROM pragma_table_info(?)
                        ORDER BY cid
                        """,
                        schema_db,
                        params=(table_name,),
                    )

                    columns_by_table[table_name] = columns["column_name"].tolist()
                    schema_by_table[table_name] = columns.to_dict(orient="records")
                    st.dataframe(columns, hide_index=True, width="stretch")

            finally:
                schema_db.close()

        show_relationship_selector(columns_by_table)

        joins = st.session_state.get("confirmed_joins", [])

        if joins:
            st.subheader("Try a join")

            def describe_join(pair):
                first, second = pair
                return f"{first[0]}.{first[1]} = {second[0]}.{second[1]}"

            selected_join = st.selectbox(
                "Confirmed relationship",
                options=joins,
                format_func=describe_join,
            )

            (table_a, key_a), (table_b, key_b) = selected_join

            column_a = st.selectbox(
                f"Show a column from {table_a}",
                options=columns_by_table[table_a],
                key=f"preview_first_{table_a}",
            )
            column_b = st.selectbox(
                f"Show a column from {table_b}",
                options=columns_by_table[table_b],
                key=f"preview_second_{table_b}",
            )

            sql = (
                f"SELECT a.{quote_identifier(column_a)} "
                f"AS {quote_identifier(f'{table_a}.{column_a}')},\n"
                f"       b.{quote_identifier(column_b)} "
                f"AS {quote_identifier(f'{table_b}.{column_b}')}\n"
                f"FROM {quote_identifier(table_a)} AS a\n"
                f"JOIN {quote_identifier(table_b)} AS b\n"
                f"  ON a.{quote_identifier(key_a)} = b.{quote_identifier(key_b)}\n"
                "LIMIT 20"
            )

            st.code(sql, language="sql")

            if st.button("Run join preview"):
                preview_db = sqlite3.connect(":memory:")
                try:
                    preview_db.deserialize(st.session_state["uploaded_db_bytes"])
                    preview_db.execute("PRAGMA query_only = ON")
                    result = pd.read_sql_query(sql, preview_db)
                except (sqlite3.Error, pd.errors.DatabaseError) as error:
                    st.error(f"Could not run the join: {error}")
                else:
                    if result.empty:
                        st.info("No rows matched on the selected columns.")
                    else:
                        st.dataframe(result, hide_index=True, width="stretch")
                finally:
                    preview_db.close()

        st.subheader("Ask about your uploaded data")

        upload_question = st.text_area(
            "Your question",
            placeholder="For example: Show each student's name and department name.",
            key="upload_question",
        )

        if upload_question.strip():
            relationships = []
            for first, second in st.session_state.get("confirmed_joins", []):
                relationships.append({
                    "left_table": first[0],
                    "left_column": first[1],
                    "right_table": second[0],
                    "right_column": second[1],
                })

            question_context = {
                "question": upload_question.strip(),
                "sql_dialect": "SQLite",
                "tables": schema_by_table,
                "confirmed_relationships": relationships,
            }

            lessons = load_lessons()

            if lessons:
                with st.spinner("Finding a relevant SQL lesson…"):
                    ranked = rank_lessons(
                        question_context["question"],
                        get_embedding_model(),
                        lessons,
                        get_lesson_vectors(lessons),
                    )

                best_lesson, score = ranked[0]
                question_context["retrieved_lessons"] = [best_lesson]

                with st.expander("What the tutor used", expanded=True):
                    st.write(best_lesson["title"])
                    st.caption(
                        f"Source: {best_lesson['source']} · Similarity: {score:.3f}"
                    )
                    st.markdown(best_lesson["text"])
            else:
                question_context["retrieved_lessons"] = []
                st.warning("No SQL lessons found. Check the knowledge folder.")

            with st.expander("View question context"):
                st.json(question_context)
                
                if st.session_state.get("prepared_sql_context") != question_context:
                 st.session_state.pop("generated_sql_answer", None)

            st.session_state["prepared_sql_context"] = question_context

    prepared_context = st.session_state.get("prepared_sql_context")

    if prepared_context:
        st.caption(f"Prepared question: {prepared_context['question']}")

        if st.button("Generate SQL", key="generate_uploaded_sql"):
            st.session_state.pop("generated_sql_answer", None)

            try:
                with st.spinner("Writing your SQL query…"):
                    answer = generate_sql_answer(prepared_context)
            except (APIError, ValueError) as error:
                st.error(f"Could not generate SQL: {error}")
            else:
                st.session_state["generated_sql_answer"] = answer

        if "generated_sql_answer" in st.session_state:
            answer = st.session_state["generated_sql_answer"]
            st.markdown(answer)

            generated_sql = extract_sql(answer)
            if generated_sql and st.button("Run query", key="run_uploaded_query"):
                try:
                    columns, rows, has_more = run_readonly_query(
                        st.session_state["uploaded_db_bytes"],
                        generated_sql,
                    )
                except sqlite3.Error as error:
                    st.error(f"Could not run this query: {error}")
                else:
                    st.subheader("Query results")
                    if rows:
                        result = pd.DataFrame(rows, columns=columns)
                        st.dataframe(result, hide_index=True, width="stretch")
                        if has_more:
                            st.caption("Showing the first 100 rows.")
                    else:
                        st.info("The query ran successfully. No rows matched.")