<?php
// index.php

// Archivo donde vamos a guardar las tareas
$archivoTareas = __DIR__ . '/tareas.txt';

// Leer tareas existentes (si el archivo existe)
$tareas = [];
if (file_exists($archivoTareas)) {
    $lineas = file($archivoTareas, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
    foreach ($lineas as $linea) {
        $tareas[] = $linea;
    }
}
?>
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <title>Mini TODO list en PHP</title>
</head>
<body>
    <h1>Mini TODO list</h1>

    <h2>Agregar tarea</h2>
    <form action="guardar_tarea.php" method="post">
        <label>
            Descripción:
            <input type="text" name="descripcion" required>
        </label>
        <button type="submit">Guardar</button>
    </form>

    <h2>Listado de tareas</h2>
    <?php if (empty($tareas)): ?>
        <p>No hay tareas cargadas todavía.</p>
    <?php else: ?>
        <ul>
            <?php foreach ($tareas as $tarea): ?>
                <li><?= htmlspecialchars($tarea) ?></li>
            <?php endforeach; ?>
        </ul>
    <?php endif; ?>
</body>
</html>
