import os, tempfile
os.environ.setdefault("DORMANCY_DB", os.path.join(tempfile.mkdtemp(prefix="dorm-test-"), "test.db"))
