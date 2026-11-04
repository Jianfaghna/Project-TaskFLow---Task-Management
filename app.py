# FILE | Bootstrap Flask dan registrasi modul

from flask import Flask, request

from taskflow.auth.api import auth_api
from taskflow.tasks.attachments import MAX_ATTACHMENT_BYTES, attachment_api
from taskflow.commands import register_commands
from taskflow.config import load_config
from taskflow.dashboard import dashboard_api
from taskflow.errors import register_error_handlers
from taskflow.extensions import csrf, db
from taskflow.pages import pages
from taskflow.auth.permissions import register_security
from taskflow.tasks.api import task_api


# BAGIAN | Membuat aplikasi dan menghubungkan modul
def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(load_config())
    if test_config is not None:
        app.config.update(test_config)
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError(
            "SECRET_KEY belum diisi. Salin .env.example ke .env dan isi secret key acak."
        )

    db.init_app(app)
    register_security(app)

    @app.before_request
    def configure_attachment_limit():
        if request.endpoint == "attachment_api.upload_attachment" or (
            request.endpoint == "task_api.create_task" and request.mimetype == "multipart/form-data"
        ):
            request.max_content_length = MAX_ATTACHMENT_BYTES + 64 * 1024

    csrf.init_app(app)
    register_error_handlers(app)
    register_commands(app)
    app.register_blueprint(auth_api)
    app.register_blueprint(pages)
    app.register_blueprint(task_api)
    app.register_blueprint(attachment_api)
    app.register_blueprint(dashboard_api)

    return app
