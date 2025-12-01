<?php
// guardar_tarea.php

$archivoTareas = __DIR__ . '/tareas.txt';

// Tomar la descripción enviada por POST
$descripcion = $_POST['descripcion'] ?? '';
$descripcion = trim($descripcion);

if ($descripcion !== '') {
    // Agregar la tarea al final del archivo
    file_put_contents($archivoTareas, $descripcion . PHP_EOL, FILE_APPEND);
}

// Redirigir de vuelta al index
header('Location: index.php');
exit;