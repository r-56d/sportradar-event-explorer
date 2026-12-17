etl.py creates the file and fills the Categories and Competitions tables from schema.sql. app.py then finds it through the line you pasted, which means "look for sportradar.db in the same folder as app.py".

Run etl.py from the same folder as app.py. etl.py saves the database in whatever folder your terminal is in, but app.py looks next to itself. If you run etl.py from a different folder, the app shows "Database not found". To avoid this, cd into the project folder first.

The database is listed in .gitignore, so it won't appear on GitHub. Anyone who clones your repo has to run etl.py once to create it.
