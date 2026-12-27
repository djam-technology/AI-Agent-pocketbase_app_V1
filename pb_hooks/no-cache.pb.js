/// <reference path="../pb_data/types.d.ts" />

// PocketBase serves static files (pb_public) with only a Last-Modified header
// and no Cache-Control, so browsers heuristically cache index.html / js / css.
// When the app behind the origin changes (e.g. another project later uses the
// same port) the browser keeps executing the previously cached frontend JS.
// Disable caching for the served web app so the browser always revalidates.
routerUse((e) => {
    const path = e.request.url.path;
    if (!path.startsWith("/api/") && !path.startsWith("/_/")) {
        e.response.header().set("Cache-Control", "no-store");
    }
    return e.next();
});
