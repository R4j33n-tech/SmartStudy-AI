from routes.auth_routes import auth_bp
from routes.upload_routes import upload_bp
from routes.study_routes import study_bp
from routes.planner_routes import planner_bp
from routes.reels_routes import reels_bp
from routes.friend_routes import friends_bp

ALL_BLUEPRINTS = [
    auth_bp,
    upload_bp,
    study_bp,
    planner_bp,
    reels_bp,
    friends_bp,
]
