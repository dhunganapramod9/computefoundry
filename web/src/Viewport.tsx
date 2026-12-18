import { Canvas, useThree } from "@react-three/fiber";
import { OrbitControls } from "@react-three/drei";
import * as T from "three";
import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { Box, Result } from "./model";
import { Focus, RotateCcw, Maximize, Layers } from "lucide-react";
const noFailures: string[] = [];
const palette: Record<string, string> = {
  rack: "#436177",
  cooler: "#2e999e",
  ups: "#ba945f",
  generator: "#778794",
  transformer: "#dc8658",
  leaf: "#7c79cf",
  spine: "#ac93db",
};
type Props = { r: Result; pick: (id: string) => void; selected: string };
function Instances({
  boxes,
  mode,
  affected,
  pick,
  selected,
  hover,
}: {
  boxes: Box[];
  mode: string;
  affected: string[];
  hover: (s: string) => void;
} & Pick<Props, "pick" | "selected">) {
  const body = useRef<T.InstancedMesh>(null!),
    trim = useRef<T.InstancedMesh>(null!),
    vents = useRef<T.InstancedMesh>(null!);
  const measure = (b: Box) =>
    mode === "Rated kW"
      ? b.kw
      : mode === "Heat"
        ? (b.heat_kw ?? 0)
        : mode === "Cost"
          ? (b.usd ?? 0)
          : mode === "Compute"
            ? (b.gpus ?? 0)
            : b.downstream.length;
  useLayoutEffect(() => {
    const lost = new Set(affected);
    const max = Math.max(1, ...boxes.map(measure));
    boxes.forEach((b, i) => {
      const x = b.x + b.w / 2,
        z = b.z + b.d / 2;
      function place(
        m: T.InstancedMesh,
        w: number,
        h: number,
        d: number,
        y: number,
        dz: number,
        color: string,
      ) {
        m.setMatrixAt(
          i,
          new T.Matrix4().makeScale(w, h, d).setPosition(x, y, z + dz),
        );
        m.setColorAt(i, new T.Color(color));
      }
      const color = lost.has(b.id)
        ? "#ff4848"
        : b.id === selected
          ? "#edffff"
          : mode === "Cost" && b.usd === null
            ? "#82858f"
            : mode === "Physical"
              ? palette[b.kind]
              : new T.Color("#233342")
                  .lerp(new T.Color("#25faff"), Math.sqrt(measure(b) / max))
                  .getStyle();
      place(body.current, b.w, b.h, b.d, b.h / 2, 0, color);
      place(
        trim.current,
        b.w * 0.92,
        0.08,
        b.d * 0.1,
        b.h - 0.03,
        b.d * (b.rotation ? 0.45 : -0.45),
        b.kind === "rack" ? "#7ef4ff" : "#d2dedc",
      );
      place(
        vents.current,
        b.w * 0.64,
        0.025,
        b.d * 0.65,
        b.h + 0.01,
        0,
        "#192733",
      );
    });
    for (const m of [body.current, trim.current, vents.current]) {
      m.instanceMatrix.needsUpdate = true;
      if (m.instanceColor) m.instanceColor.needsUpdate = true;
      m.computeBoundingSphere();
    }
  }, [boxes, affected, mode, selected]);
  return (
    <>
      {[body, trim, vents].map((ref, i) => (
        <instancedMesh
          key={i}
          ref={ref}
          raycast={i === 0 ? T.InstancedMesh.prototype.raycast : () => {}}
          args={[undefined, undefined, boxes.length]}
          onPointerOver={(e) => {
            e.stopPropagation();
            hover(boxes[e.instanceId!].id);
          }}
          onPointerOut={() => hover("")}
          onClick={(e) => {
            e.stopPropagation();
            if (e.delta < 5) pick(boxes[e.instanceId!].id);
          }}
        >
          <boxGeometry />
          <meshStandardMaterial roughness={0.8} />
        </instancedMesh>
      ))}
    </>
  );
}
function Camera({
  cx,
  cz,
  span,
  view,
}: {
  cx: number;
  cz: number;
  span: number;
  view: string;
}) {
  const { camera, size, invalidate } = useThree();
  useLayoutEffect(() => {
    const aspect = size.width / size.height;
    const dist = span * Math.max(1, 1 / aspect) * 1.65;
    if (camera instanceof T.OrthographicCamera) {
      camera.zoom =
        Math.min(size.width, size.height) /
        (span * (view === "Plan" ? 1.28 : aspect > 1.35 ? 1.15 : 1.55));
      camera.updateProjectionMatrix();
    }
    camera.position.set(
      cx + dist * (view === "Plan" ? 0 : 0.68),
      dist * (view === "Perspective" ? 0.38 : view === "Plan" ? 1 : 0.82),
      cz +
        dist *
          (view === "Plan" ? 0.0001 : view === "Perspective" ? 0.82 : -0.65),
    );
    camera.lookAt(cx, 0, cz);
    invalidate();
  }, [cx, cz, span, view, camera, size, invalidate]);
  return (
    <OrbitControls
      enableDamping={false}
      makeDefault
      target={[cx, 0, cz]}
      maxPolarAngle={Math.PI / 2 - 0.01}
      minDistance={2}
      maxDistance={50000}
    />
  );
}
export default function Viewport({ r, pick, selected }: Props) {
  const [view, V] = useState("Axon"),
    [layer, L] = useState("All"),
    [mode, M] = useState("Physical"),
    [focus, F] = useState(""),
    [hover, H] = useState(""),
    [reset, R] = useState(0);
  const scene = r.scene,
    box = scene.boxes.find((b) => b.id === focus);
  const boxes = useMemo(
    () =>
      scene.boxes.filter(
        (b) =>
          layer === "All" ||
          (layer === "Halls"
            ? ["rack", "leaf", "spine"].includes(b.kind)
            : layer === b.kind),
      ),
    [scene, layer],
  );
  const site = layer === "Site";
  const w = site
      ? +r.inputs.width_m
      : Math.max(...[...scene.floors, ...boxes].map((b) => b.x + b.w)),
    d = site
      ? +r.inputs.depth_m
      : Math.max(...[...scene.floors, ...boxes].map((b) => b.z + b.d));
  const span = box ? Math.max(7, box.d * 2) : Math.max(w, d);
  return (
    <section className="viewport">
      <Canvas
        frameloop="demand"
        dpr={[1, 1.6]}
        camera={{ fov: 42, near: 0.1, far: 80000 }}
        key={view}
        orthographic={view !== "Perspective"}
        gl={{ antialias: true, powerPreference: "high-performance" }}
      >
        <Camera
          key={reset}
          view={view}
          cx={box ? box.x + box.w / 2 : w / 2}
          cz={box ? box.z + box.d / 2 : d / 2}
          span={span}
        />
        <ambientLight intensity={1.2} />
        <directionalLight position={[25, 60, -30]} intensity={2.4} />
        <gridHelper
          args={[800, 200, "#394854", "#1e2b34"]}
          position={[0, -0.2, 0]}
        />
        {site && (
          <mesh position={[w / 2, -0.18, d / 2]}>
            <boxGeometry args={[w, 0.01, d]} />
            <meshBasicMaterial color="#1a2b37" />
          </mesh>
        )}
        {site && (
          <mesh position={[w / 2, -0.15, (d + scene.reserve_start) / 2]}>
            <boxGeometry args={[w, 0.03, d - scene.reserve_start]} />
            <meshBasicMaterial color="#20564d" />
          </mesh>
        )}
        {scene.floors.map((b) => (
          <mesh key={b.id} position={[b.x + b.w / 2, -0.06, b.z + b.d / 2]}>
            <boxGeometry args={[b.w - 0.25, 0.1, b.d - 0.25]} />
            <meshStandardMaterial color="#26343e" />
          </mesh>
        ))}
        <Instances
          boxes={site ? scene.boxes : boxes}
          mode={mode}
          pick={pick}
          selected={selected}
          affected={r.impact?.affected ?? noFailures}
          hover={H}
        />
      </Canvas>
      <div className="floating">
        <select
          aria-label="Camera"
          value={view}
          onChange={(e) => V(e.target.value)}
        >
          {["Axon", "Plan", "Perspective"].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
        <Layers />
        <select
          aria-label="Layer"
          value={layer}
          onChange={(e) => {
            L(e.target.value);
            F("");
          }}
        >
          {[
            "All",
            "Site",
            "Halls",
            ...new Set(scene.boxes.map((b) => b.kind)),
          ].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
        <select
          aria-label="Metric"
          value={mode}
          onChange={(e) => M(e.target.value)}
        >
          {["Physical", "Rated kW", "Heat", "Cost", "Compute", "Links"].map(
            (v) => (
              <option key={v}>{v}</option>
            ),
          )}
        </select>
        <button
          title="Focus selection"
          disabled={!selected}
          onClick={() => {
            L("All");
            F(selected);
            R(reset + 1);
          }}
        >
          <Focus />
        </button>
        <button
          title="Fit site"
          onClick={() => {
            F("");
            L("Site");
            R(reset + 1);
          }}
        >
          <Maximize />
        </button>
        <button
          title="Reset view"
          onClick={() => {
            V("Axon");
            F("");
            L("All");
            M("Physical");
            R(reset + 1);
          }}
        >
          <RotateCcw />
        </button>
      </div>
      <div className="legend">
        {hover ||
          (mode === "Physical" ? (
            <>
              {Object.entries(palette).map(([k, v]) => (
                <span key={k}>
                  <i style={{ background: v }} />
                  {k}
                </span>
              ))}
              {site && " • green reserve"}
            </>
          ) : (
            "Dark → cyan · relative " +
            mode +
            " / visible maximum" +
            (mode === "Cost" && boxes.some((b) => b.usd === null)
              ? " · grey = bundled"
              : "")
          ))}
      </div>
    </section>
  );
}
