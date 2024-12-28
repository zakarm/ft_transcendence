import logging

from django.core.cache import cache
from django.db.models import Count, Max, Q

from game.models import Match

logger = logging.getLogger(__name__)

NOT_ENOUGH = {"error": "Not enough match data to generate future predictions"}
KEPT_FOR = 24 * 60 * 60


def predict_scores(user):
    """The user's likely scores for 30 days after their last match.

    Fitting the model takes seconds on a small server, and its answer only changes when the user
    has played again, so it is kept until then.
    """
    matches = Match.objects.filter(Q(user_one=user) | Q(user_two=user))
    played = matches.aggregate(count=Count("match_id"), last=Max("match_id"))
    if played["count"] < 2:
        return NOT_ENOUGH
    key = f"predictions:{user.id}:{played['count']}:{played['last']}"
    predictions = cache.get(key)
    if predictions is None:
        predictions = fit(user, matches)
        cache.set(key, predictions, KEPT_FOR)
    return predictions


def fit(user, matches):
    # Imported here because they add a lot of memory and start-up time.
    import pandas as pd
    from prophet import Prophet

    df = pd.DataFrame(
        {
            "ds": match.match_start,
            "y": match.score_user_one if match.user_one_id == user.id else match.score_user_two,
        }
        for match in matches
    )
    df["ds"] = pd.to_datetime(df["ds"]).dt.tz_localize(None)

    try:
        model = Prophet()
        model.fit(df)
        forecast = model.predict(model.make_future_dataframe(30))
    except Exception:
        logger.exception("Could not predict future scores for user %s", user.id)
        return NOT_ENOUGH
    forecast["yhat"] = forecast["yhat"].clip(lower=0, upper=7)
    return [
        {"date": row["ds"].strftime("%Y-%m-%d"), "predicted_score": row["yhat"]}
        for _, row in forecast.iterrows()
    ]
