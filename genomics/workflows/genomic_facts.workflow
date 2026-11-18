# This is a config file for uploading one or more files to create tables from in your study.

# This handles the file upload and SQL creation for you. It just needs to know the file path,
# what you want to name it, and an optional param for text files

# config_type should  be "file_upload" - we use this to distinguish from other
# configurable builders
config_type="file_upload"

# The rest of the entries in this workflow should all be in the tables dictionary.
# The keys in the table dictionary define your table names, and the study name will
# automatically be prepended from the prefix in your manifest.
# So an entry like [tables.my_table] results in a table like `my_study__my_table`.
[tables.disease_genes]
# `file` should be a relative path from your workflow to the file you want to upload
files = ["diseases.csv"]
