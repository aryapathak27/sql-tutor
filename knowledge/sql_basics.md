# SQL Tutor lessons

## INNER JOIN — Show matching records from two tables

Use an INNER JOIN when the question asks for information from two related
tables and only matching records should appear. Use the confirmed relationship
to choose the columns in the ON condition.

Example question: Which students have a matching department, and what is its name?

```sql
SELECT s.name, d.department_name
FROM students AS s
INNER JOIN departments AS d
    ON s.department_id = d.department_id;
```

A student appears once for each matching department row. If there is no match,
that student is left out.

## LEFT JOIN — Keep every record from the first table

Use a LEFT JOIN when the question asks to include everyone from the first
table, even when a related record is missing.

Example question: Show every student, including those without a matching department.

```sql
SELECT s.name, d.department_name
FROM students AS s
LEFT JOIN departments AS d
    ON s.department_id = d.department_id;
```

The students table goes on the left because every student should appear.
If no department matches, department_name is NULL for that student.

## WHERE and ORDER BY — Filter and rank numeric values

Use WHERE to keep rows that meet a condition. Use ORDER BY with DESC to
show the largest values first. Check the column type before comparing numbers.

Example question: Which students have a CGPA above 8.5, highest first?

```sql
SELECT roll_no, name, cgpa
FROM csv_students
WHERE cgpa > 8.5
ORDER BY cgpa DESC;
```

"Above 8.5" uses >. "At least 8.5" uses >= and includes students at exactly 8.5.
