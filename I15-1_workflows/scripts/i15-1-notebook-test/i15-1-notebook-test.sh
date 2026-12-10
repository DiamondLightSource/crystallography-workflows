#!/bin/bash
python -m venv /tmp/venv
/tmp/venv/bin/pip install -r /tmp/requirements.txt
/tmp/venv/bin/python -m ipykernel install --prefix=/tmp/venv --name=venv
/tmp/venv/bin/python -m papermill /tmp/notebook.ipynb /tmp/notebook-parametrized.ipynb \
  -p inpath 'dls/session/processed/{{workflow.parameters.processed_file}}'

/tmp/venv/bin/python -m jupyter nbconvert --execute --allow-errors --to html --output notebook --output-dir /tmp /tmp/notebook-parametrized.ipynb
