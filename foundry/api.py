from pathlib import Path
from time import perf_counter

from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import layout, parse, simulate, solve
from .audit import reconcile
from .catalog import catalog
from .report import export

app = FastAPI(title="ComputeFoundry")
root = Path(__file__).resolve().parents[1]


class Request(BaseModel):
    yaml: str = Field(max_length=32000)
    design: str | None = None
    failure: str | None = None


@app.get("/api/library")
def library() -> dict:
    return {
        "examples": {
            p.stem: p.read_text() for p in sorted((root / "examples").glob("*.yaml"))
        },
        "catalog": catalog(),
    }


@app.post("/api/run")
@app.post("/api/export/{fmt}")
def run(body: Request, fmt: str | None = None):
    try:
        c = parse(body.yaml)
        t = perf_counter()
        result = solve(c)
        duration = (perf_counter() - t) * 1000
        if not result["designs"]:
            if fmt:
                raise ValueError("No feasible design")
            return result
        d = next(
            (
                x
                for x in result["designs"]
                if body.design is None or x["id"] == body.design
            ),
            None,
        )
        if not d:
            raise ValueError("Unknown design")
        scene = layout(c, d)
        if fmt:
            return Response(
                export(c, result, d, scene, fmt), media_type="application/octet-stream"
            )
        audit = (
            reconcile({"result": result, "selected": d["id"], "scene": scene})
            if c.support
            else None
        )
        impact = simulate(c, d, scene, body.failure) if body.failure else None
        return {
            **result,
            "runtime_ms": duration,
            "scene": scene,
            "selected": d["id"],
            "impact": impact,
            "audit": audit,
        }
    except ValueError as e:
        raise HTTPException(422, detail=str(e)) from e


if (root / "web/dist").is_dir():
    app.mount("/", StaticFiles(directory=root / "web/dist", html=True), name="ui")
