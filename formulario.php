<?php
// formulario.php
?>
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <title>Formulario simple</title>
</head>
<body>
    <h1>Cargar una tarea</h1>
    <form action="procesar.php" method="post">
        <label>
            Descripción de la tarea:
            <input type="text" name="descripcion">
        </label>
        <button type="submit">Guardar</button>
    </form>
</body>
</html>
