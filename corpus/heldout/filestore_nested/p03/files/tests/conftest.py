import os

# The test-suite exercises the nested-name code path, which production
# deployments enable individually (see filestore.store.NESTED_NAMES_ENABLED).
os.environ.setdefault("FILESTORE_NESTED_NAMES", "1")
