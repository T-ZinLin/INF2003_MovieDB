"""Stage 4 application factory; importing or creating the app performs no DB I/O."""

from flask import Flask

from .config import environment_config
from .db import init_app
from .presentation import DISPLAY_FILTERS, profile_value, utc_date
from .catalogue import TEMPLATE_POLICY
from .analytics_policy import TEMPLATE_POLICY as ANALYTICS_TEMPLATE_POLICY
from .routes import main
from .demo_ui import demo


def create_app(test_config=None):
    app = Flask(__name__)
    app.config["DEMO_WRITES_ENABLED"] = False
    app.config.from_mapping(environment_config(load_local=test_config is None))
    if test_config is not None:
        app.config.update(test_config)
    init_app(app)
    app.add_template_filter(profile_value)
    app.add_template_filter(utc_date)
    for name, display in DISPLAY_FILTERS.items():
        app.add_template_filter(display, name)
    app.jinja_env.globals.update(TEMPLATE_POLICY)
    app.jinja_env.globals.update(ANALYTICS_TEMPLATE_POLICY)
    app.register_blueprint(main)
    app.register_blueprint(demo)
    return app
