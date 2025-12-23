import numpy as np
import matplotlib.pyplot as plt
import argparse
from pathlib import Path
import re
import json
import time
import sys

RESULTS_BEGIN = "### RESULTADOS_TF_BEGIN"
RESULTS_END = "### RESULTADOS_TF_END"

# region agent debug logging
_DEBUG_LOG_PATH = r"c:\wamp64\www\curso-php\.cursor\debug.log"


def _dbg(hypothesisId: str, location: str, message: str, data: dict | None = None, runId: str = "run1"):
    try:
        payload = {
            "id": f"log_{int(time.time() * 1000)}_{hypothesisId}",
            "timestamp": int(time.time() * 1000),
            "location": location,
            "message": message,
            "data": data or {},
            "sessionId": "debug-session",
            "runId": runId,
            "hypothesisId": hypothesisId,
        }
        with open(_DEBUG_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")
    except Exception:
        # No hacemos fallar el cálculo por logging
        pass

# endregion agent debug logging

# region agent log
_dbg("H0", "Factor de torque AIB.py:module", "Modulo importado (script ejecutándose)", {"cwd": str(Path.cwd())}, runId="import")
# endregion agent log


def _parse_kv_txt(txt_path: str | Path) -> dict:
    """
    Lee un .txt con líneas tipo:
      A=181.10
      C: 120.08
    Ignora líneas vacías y comentarios que empiezan con # o //.
    """
    path = Path(txt_path)
    raw = path.read_text(encoding="utf-8", errors="replace")
    data: dict[str, str] = {}

    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or s.startswith("//"):
            continue

        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*[:=]\s*(.+?)\s*$", s)
        if not m:
            continue
        key = m.group(1).strip()
        val = m.group(2).strip()
        data[key] = val

    return data


def _to_float(v: str) -> float:
    # Soporta coma decimal por si el txt viene como "181,10"
    return float(v.replace(",", "."))


def calcular_torque_factor_desde_parametros(
    params: dict, radio_override: float | None = None
) -> tuple[list[int], list[float], float, float]:
    """
    Devuelve:
      theta_list_deg, tf_values, K, phi
    """
    required_base = ["A", "C", "P", "H", "I", "G"]
    missing = [k for k in required_base if k not in params]
    if radio_override is None and "R" not in params:
        missing.append("R")
    if missing:
        raise ValueError(f"Faltan parámetros requeridos en el .txt: {', '.join(missing)}")

    A = _to_float(params["A"])
    C = _to_float(params["C"])
    P = _to_float(params["P"])
    H = _to_float(params["H"])
    I = _to_float(params["I"])
    G = _to_float(params["G"])
    R = radio_override if radio_override is not None else _to_float(params["R"])

    step_deg = int(_to_float(params.get("step_deg", "15")))

    # --- 2. CÁLCULOS PREVIOS (API 11E) ---
    # K: Distancia Cigüeñal-Saddle
    # Se usa H-G según diagrama API
    H_minus_G = H - G
    K = np.sqrt(I**2 + H_minus_G**2)

    # Phi (φ): Ángulo de desfasaje estructural (Eq B-2)
    phi = np.arctan2(I, H_minus_G)

    # --- 3. GENERACIÓN DE LA TABLA ---
    angulos = range(0, 361, step_deg)

    tf_values: list[float] = []
    theta_list_deg: list[int] = []

    for theta_deg in angulos:
        theta = np.radians(theta_deg)

        # --- ECUACIONES API 11E (Apéndice B) ---
        delta = theta - phi

        # Eq B-3 (Beta)
        num_beta = C**2 + P**2 - K**2 - R**2 + 2 * K * R * np.cos(delta)
        den_beta = 2 * C * P
        beta = np.arccos(np.clip(num_beta / den_beta, -1, 1))

        # Distancia J (ley de cosenos)
        J_sq = K**2 + R**2 - 2 * K * R * np.cos(delta)
        J = np.sqrt(J_sq)

        # Eq B-4 (Chi) (en la norma suele aparecer como χ)
        num_chi = C**2 + J_sq - P**2
        den_chi = 2 * C * J
        chi = np.arccos(np.clip(num_chi / den_chi, -1, 1))

        # Eq B-5 (Rho)
        rho = np.arcsin(np.clip((R * np.sin(delta)) / J, -1, 1))

        # Eq B-6 (Psi)
        psi = chi - rho

        # Eq B-7 (Alpha)
        alpha = beta + psi - delta

        # Eq B-1 (Torque Factor)
        if abs(np.sin(beta)) < 1e-9:
            tf = 0.0
        else:
            tf = (A * R * np.sin(alpha)) / (C * np.sin(beta))

        tf_values.append(float(tf))
        theta_list_deg.append(int(theta_deg))

    return theta_list_deg, tf_values, float(K), float(phi)


def _format_resultados_txt(
    theta_list_deg: list[int],
    tf_values: list[float],
    K: float,
    phi: float,
    meta: dict,
) -> str:
    model = meta.get("model", "")
    step_deg = meta.get("step_deg", "15")
    torque_fabricante_90 = meta.get("torque_fabricante_90", "")
    radio = meta.get("radio")
    radio_name = meta.get("radio_name", "")

    lines = [
        RESULTS_BEGIN,
        f"model={model}".rstrip(),
        f"step_deg={step_deg}".rstrip(),
        f"radio_name={radio_name}".rstrip(),
        (f"R={radio:.6f}" if radio is not None else "R=").rstrip(),
        f"K={K:.6f}",
        f"phi_deg={np.degrees(phi):.6f}",
        f"torque_fabricante_90={torque_fabricante_90}".rstrip(),
        "ANGULO_DEG\tTF",
    ]
    for th, tf in zip(theta_list_deg, tf_values):
        lines.append(f"{th}\t{tf:.6f}")
    lines.append(RESULTS_END)
    return "\n".join(lines) + "\n"


def _upsert_resultados_en_txt(original: str, resultados_block: str) -> str:
    """
    Inserta o reemplaza el bloque entre RESULTS_BEGIN y RESULTS_END.
    """
    pattern = re.compile(
        re.escape(RESULTS_BEGIN) + r"[\s\S]*" + re.escape(RESULTS_END) + r"\s*",
        re.MULTILINE,
    )

    if pattern.search(original):
        return pattern.sub(resultados_block, original)

    # Si no existe bloque, lo apendea al final con una línea en blanco.
    original = original.rstrip() + "\n\n"
    return original + resultados_block


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Calcula Torque Factor (API 11E, Apéndice B) leyendo parámetros desde un .txt y escribiendo resultados en tf_results.txt."
    )
    parser.add_argument(
        "--input",
        "-i",
        dest="input_txt",
        default="tf_parametros_ejemplo.txt",
        help="Ruta al .txt con parámetros (A, C, P, H, I, G, R). Default: tf_parametros_ejemplo.txt",
    )
    parser.add_argument(
        "--output",
        "-o",
        dest="output_txt",
        default=None,
        help="Ruta de salida. Si no se indica, escribe 'tf_results.txt' en la misma carpeta del .txt de entrada.",
    )
    parser.add_argument(
        "--no-plot",
        action="store_true",
        help="No mostrar gráfico (solo calcula y escribe el txt).",
    )
    parser.add_argument(
        "--run-id",
        dest="run_id",
        default="run1",
        help="Identificador para debug (queda en el log).",
    )
    args = parser.parse_args()

    # region agent log
    _dbg(
        "H1",
        "Factor de torque AIB.py:__main__",
        "Args parseados",
        {
            "argv": sys.argv,
            "input_txt": args.input_txt,
            "output_txt": args.output_txt,
            "no_plot": args.no_plot,
            "py_executable": sys.executable,
            "__file__": __file__,
        },
        runId=args.run_id,
    )
    # endregion agent log

    # Modo txt
    in_path = Path(args.input_txt)
    # region agent log
    _dbg(
        "H4",
        "Factor de torque AIB.py:__main__",
        "Entrando a modo txt",
        {"in_path": str(in_path), "exists": in_path.exists()},
        runId=args.run_id,
    )
    # endregion agent log

    kv = _parse_kv_txt(in_path)
    # region agent log
    _dbg(
        "H3",
        "Factor de torque AIB.py:_parse_kv_txt",
        "KV parseado",
        {"keys": sorted(list(kv.keys()))[:50], "count": len(kv)},
        runId=args.run_id,
    )
    # endregion agent log

    def _extract_radios(params: dict) -> list[tuple[str, float]]:
        radios: list[tuple[str, float]] = []
        for key in ("R1", "R2", "R3"):
            if key in params:
                try:
                    radios.append((key, _to_float(params[key])))
                except ValueError as e:
                    raise ValueError(f"Valor inválido para {key}: {params[key]!r}") from e

        if not radios and "R" in params:
            try:
                radios.append(("R", _to_float(params["R"])))
            except ValueError as e:
                raise ValueError(f"Valor inválido para R: {params['R']!r}") from e

        if not radios:
            raise ValueError("No se encontró ningún radio (R o R1/R2/R3) en el archivo de parámetros.")

        return radios

    radios = _extract_radios(kv)
    # region agent log
    _dbg(
        "H3",
        "Factor de torque AIB.py:_extract_radios",
        "Radios detectados",
        {"radios": radios},
        runId=args.run_id,
    )
    # endregion agent log

    resultados_blocks: list[str] = []
    for radio_name, radio_value in radios:
        theta_list_deg, tf_values, K, phi = calcular_torque_factor_desde_parametros(kv, radio_override=radio_value)
        # region agent log
        _dbg(
            "H3",
            "Factor de torque AIB.py:calcular_torque_factor_desde_parametros",
            "Cálculo TF completo",
            {"n": len(tf_values), "K": K, "phi_deg": float(np.degrees(phi)), "radio": radio_value, "radio_name": radio_name},
            runId=args.run_id,
        )
        # endregion agent log

        resultados_block = _format_resultados_txt(
            theta_list_deg,
            tf_values,
            K,
            phi,
            meta={
                "model": kv.get("model", ""),
                "step_deg": kv.get("step_deg", "15"),
                "torque_fabricante_90": kv.get("torque_fabricante_90", ""),
                "radio": radio_value,
                "radio_name": radio_name,
            },
        )
        resultados_blocks.append(resultados_block)

    resultados_block = "\n\n".join(resultados_blocks)

    out_path = Path(args.output_txt) if args.output_txt else (in_path.parent / "tf_results.txt")
    # region agent log
    _dbg(
        "H2",
        "Factor de torque AIB.py:__main__",
        "Paths entrada/salida resueltos",
        {
            "cwd": str(Path.cwd()),
            "in_path": str(in_path),
            "in_path_resolved": str(in_path.resolve()),
            "out_path": str(out_path),
            "out_path_resolved": str(out_path.resolve()),
        },
        runId=args.run_id,
    )
    # endregion agent log

    try:
        same_file = in_path.resolve() == out_path.resolve()

        if same_file:
            # Si escribimos sobre el mismo archivo de parámetros, preservamos su contenido
            # y solo reemplazamos/insertamos el bloque de resultados.
            original = in_path.read_text(encoding="utf-8", errors="replace")
            updated = _upsert_resultados_en_txt(original, resultados_block)
            out_text = updated
            write_mode = "upsert_in_place"
        else:
            # Si el output es un archivo aparte (ej: tf_results.txt), lo tratamos como “reporte”
            # y lo sobrescribimos completo en cada corrida.
            out_text = resultados_block
            write_mode = "overwrite_results_only"

        out_path.write_text(out_text, encoding="utf-8")
        try:
            st = out_path.stat()
            out_meta = {"exists": out_path.exists(), "size": st.st_size, "mtime": st.st_mtime}
        except Exception as e2:
            out_meta = {"exists": out_path.exists(), "stat_error": repr(e2)}
        # region agent log
        _dbg(
            "H5",
            "Factor de torque AIB.py:__main__",
            "Escritura OK",
            {
                "out_path": str(out_path),
                "write_mode": write_mode,
                "same_file": same_file,
                "content_chars": len(out_text),
                "file": out_meta,
            },
            runId=args.run_id,
        )
        # endregion agent log
    except Exception as e:
        # region agent log
        _dbg(
            "H5",
            "Factor de torque AIB.py:__main__",
            "Fallo escribiendo salida",
            {"out_path": str(out_path), "error": repr(e)},
            runId=args.run_id,
        )
        # endregion agent log
        raise

    # Plot opcional
    if not args.no_plot:
        plt.figure(figsize=(10, 6))
        plt.plot(theta_list_deg, tf_values, "o-", linewidth=2, color="#b22222", label="Cálculo Script (Exacto)")

        # Punto opcional del fabricante a 90° (si fue proporcionado)
        if "torque_fabricante_90" in kv:
            try:
                torque_fab_90 = _to_float(kv["torque_fabricante_90"])
                plt.scatter([90], [torque_fab_90], color="royalblue", zorder=5, s=60, label="Fabricante (90°)")
            except ValueError:
                pass

        title_model = kv.get("model", "").strip()
        title = f"Factor de Torque ({title_model})" if title_model else "Factor de Torque"
        plt.title(title, fontsize=12)
        plt.xlabel("Ángulo de Manivela (Grados)", fontsize=10)
        plt.ylabel("Factor de Torque (Pulgadas)", fontsize=10)
        plt.grid(True, which="both", linestyle="--", alpha=0.6)
        plt.axhline(0, color="black", linewidth=0.8)
        plt.xlim(0, 360)
        plt.xticks(np.arange(0, 361, 30))
        plt.legend()
        plt.tight_layout()
        plt.show()
    