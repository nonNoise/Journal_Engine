"""Export the complete published site, independent of editor selection or filters."""
from app.services import storage, exporter
from app.services.catalog_exporter import export_catalog


def export_all():
    with storage.LOCK:
        articles=[row for row in storage.articles() if row['status']=='published']
        for row in articles:
            article=storage.read(row['id'])
            exporter.export(row['id'],'all',article['version'])
        return export_catalog('all',[row['id'] for row in articles])
