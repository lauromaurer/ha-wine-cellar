# Plain sqlite3, no ORM

The backend talks to SQLite through Python's built-in `sqlite3` module with hand-written SQL and numbered migration files, not through an ORM such as SQLAlchemy or SQLModel. The data model is small (a handful of tables), the database lives in the app's `/data` folder on a Raspberry Pi, and readable SQL is easier to learn from and debug than ORM-generated queries. Revisit if the model grows well beyond ten tables or needs complex relationship loading.
