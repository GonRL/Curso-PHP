<?php
// procesar.php

$descripcion = $_POST['descripcion'] ?? '';

?>
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <title>Resultado</title>
</head>
<body>
    <h1>Resultado</h1>

    <?php if ($descripcion === ''): ?>
        <p>No ingresaste ninguna descripción.</p>
    <?php else: ?>
        <p>La tarea que cargaste es: <strong><?= htmlspecialchars($descripcion) ?></strong></p>
    <?php endif; ?>

    <p><a href="formulario.php">Volver al formulario</a></p>
</body>
</html>
