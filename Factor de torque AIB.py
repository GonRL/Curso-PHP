import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

def replicar_tabla_fabricante():
    # --- 1. DATOS EXACTOS DE LA TABLA (Imagen 441bbf) ---
    # Modelo C912D-365-192
    A = 181.10
    C = 120.08
    P = 149.61
    H = 263.39
    I = 120.08
    G = 113.78
    R = 53.54

    # --- 2. CÁLCULOS PREVIOS (API 11E) ---
    # K: Distancia Cigüeñal-Saddle
    # Se usa H-G según diagrama API
    H_minus_G = H - G
    K = np.sqrt(I**2 + H_minus_G**2)
    
    # Phi (φ): Ángulo de desfasaje estructural (Eq B-2)
    # phi = arctan(I / (H - G))
    phi = np.arctan2(I, H_minus_G)
    
    print(f"--- VERIFICACIÓN DE PARÁMETROS ---")
    print(f"K calculado: {K:.3f} (Tabla dice 199.9)")
    print(f"Phi calculado: {np.degrees(phi):.3f} grados")
    print("-" * 50)

    # --- 3. GENERACIÓN DE LA TABLA ---
    resultados = []
    
    # Iteramos cada 15 grados como pide la tabla
    # Nota: El bucle va de 0 a 360
    angulos = range(0, 361, 15)
    
    print(f"{'ANGULO':^8} | {'TF MIO':^10} | {'FABRICANTE':^10} | {'DIFF':^10}")
    print("-" * 50)

    # Valores de referencia del fabricante (manuales de tu imagen 441bbf para comparar)
    # Solo algunos puntos clave para verificar en consola
    ref_values = {
        #90:67.194
    }

    tf_values = []
    theta_list = []

    for theta_deg in angulos:
        theta = np.radians(theta_deg)
        
        # --- IMPLEMENTACIÓN LITERAL DE ECUACIONES API 11E (Imagen 448899) ---
        
        # El término (theta - phi) se usa repetidamente
        delta = theta - phi
        
        # Eq B-3 (Beta) - Numerador y Denominador
        # cos(beta) = (C^2 + P^2 - K^2 - R^2 + 2KR cos(delta)) / 2CP
        num_beta = C**2 + P**2 - K**2 - R**2 + 2*K*R*np.cos(delta)
        den_beta = 2 * C * P
        beta = np.arccos(np.clip(num_beta / den_beta, -1, 1))
        
        # Eq B-4 (Chi)
        # Necesitamos J primero (distancia Saddle-CrankPin)
        # Por ley de cosenos: J^2 = K^2 + R^2 - 2KR cos(delta)
        J_sq = K**2 + R**2 - 2*K*R*np.cos(delta)
        J = np.sqrt(J_sq)
        
        num_chi = C**2 + J_sq - P**2
        den_chi = 2 * C * J
        chi = np.arccos(np.clip(num_chi / den_chi, -1, 1))
        
        # Eq B-5 (Rho)
        # rho = arcsin( R sin(delta) / J )
        # Numpy maneja el signo automáticamente
        rho = np.arcsin(np.clip((R * np.sin(delta)) / J, -1, 1))
        
        # Eq B-6 (Psi)
        psi = chi - rho
        
        # Eq B-7 (Alpha)
        alpha = beta + psi - delta
        
        # Eq B-1 (Torque Factor)
        # TF = (A * R * sin(alpha)) / (C * sin(beta))
        if abs(np.sin(beta)) < 1e-9:
            tf = 0
        else:
            tf = (A * R * np.sin(alpha)) / (C * np.sin(beta))
        
        # Guardar datos
        tf_values.append(tf)
        theta_list.append(theta_deg)
        
        # Comparación en consola
        ref = ref_values.get(theta_deg, float('nan'))
        diff_str = f"{tf - ref:.3f}" if not np.isnan(ref) else "-"
        ref_str = f"{ref:.3f}" if not np.isnan(ref) else "-"
        
        print(f"{theta_deg:5d}°   | {tf:8.3f}   | {ref_str:8s}   | {diff_str:8s}")

    # --- 4. VISUALIZACIÓN ---
    plt.figure(figsize=(10, 6))
    plt.plot(theta_list, tf_values, 'o-', linewidth=2, color='#b22222', label='Cálculo Script (Exacto)')
    
    # Graficar puntos del fabricante si coinciden
    puntos_clave_x = list(ref_values.keys())
    puntos_clave_y = list(ref_values.values())
    plt.scatter(puntos_clave_x, puntos_clave_y, color='blue', zorder=5, label='Puntos Fabricante (Img 441bbf)')
    
    plt.title('Comparativa: Script vs Datos de Fabricante (C912D-365-192)', fontsize=12)
    plt.xlabel('Ángulo de Manivela (Grados)', fontsize=10)
    plt.ylabel('Factor de Torque (Pulgadas)', fontsize=10)
    plt.grid(True, which='both', linestyle='--', alpha=0.6)
    plt.axhline(0, color='black', linewidth=0.8)
    
    # Invertir eje X si se quiere ver como "hacia el pozo" o dejar estándar
    plt.xlim(0, 360)
    plt.xticks(np.arange(0, 361, 30))
    
    plt.legend()
    plt.tight_layout()
    plt.show()

if __name__ == "__main__":
    replicar_tabla_fabricante()
    