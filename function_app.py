"""HTTP and scheduled entry points. The timer has no public URL."""
import logging
import azure.functions as func

from catalog import transfer, InUse
from gallery_store import AzureGallery
from web import site

app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)
store = AzureGallery()
gateway = func.WsgiMiddleware(site("azure", store).wsgi_app)


@app.function_name(name="Gallery")
@app.route(route="{*path}", methods=["GET", "POST", "HEAD"])
def gallery(req: func.HttpRequest, context: func.Context) -> func.HttpResponse:
    return gateway.handle(req, context)


@app.function_name(name="PublishEdition")
@app.timer_trigger(schedule="%PLINTH_CLOCK%", arg_name="tick",
                   run_on_startup=False, use_monitor=True)
def publish(tick: func.TimerRequest) -> None:
    try:
        edition = transfer(store, "scheduled")
        logging.info("Edition %s inserted %d records", edition["run_id"], edition["added"])
    except InUse:
        logging.info("Publisher already active. Pending labels remain available.")
