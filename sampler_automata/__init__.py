"""Sampler Autómata: drum machine generativa. Un autómata celular de 8x8 decide
qué suena y un patch de Pure Data lleva el tempo y reproduce los samples.

Módulos:
    constantes    medidas, colores, puertos, carpetas e instrumentos
    automata      leyes del autómata y lectura de la fila (snare)
    osc           mensajes OSC con Pd (envío y recepción)
    puredata      buscar, abrir y cerrar Pd; salidas de audio
    procesos      ventanas y diálogos en procesos aparte
    preferencias  lo que se recuerda entre sesiones
    archivos      samples y grabaciones en disco
    controles     slider, interruptor, selector y texto (con caché)
    dibujo        matriz, lecturas y cuadros de la ventana principal
    ventanas      ventana Mixer
    voz           ventana Voz (la voz que modifican los instrumentos)
    acerca        ventana Acerca de
    dialogos      diálogos "Abrir" y "Guardar como" de Windows
    app           la ventana principal
    inicio        punto de entrada (elige qué ventana correr)
"""
