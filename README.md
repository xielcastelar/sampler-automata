# Sampler Autómata

Un secuenciador basado en autómatas celulares.

Una matriz de 8x8 (o 64x64) evoluciona según el Juego de la Vida u otras leyes, y cada fila se lee como un compás: lo que está vivo y lo que está muerto decide qué suena. Se siembra un estado inicial, se elige una ley y el ritmo cambia solo, generación tras generación.

Este instrumento lleva algunos nombres y categorías propios de las cajas de ritmos y secuenciadores clásicos. No les hagas caso, es mejor explorar y expandir sus posibilidades.

**Probalo en el navegador:** [xielcastelar.github.io/sampler-automata](https://xielcastelar.github.io/sampler-automata/)

## Cómo lee la matriz

Cada fila es un compás y cada casilla, un paso. Tres instrumentos leen la fila de maneras distintas:

| Instrumento | Cómo lee la fila |
| --- | --- |
| Kick | Suena en cada paso cuya casilla está viva. |
| Snare | Suena una vez por fila, en el medio del hueco más largo de casillas muertas (la fila se lee como un círculo). |
| Hihat | En cada casilla muerta, suena tantas veces como vecinas vivas tenga (hasta 4), repartidas dentro del paso. |

Además hay una **voz**: un sample largo, cargado por quien lo usa, que suena en bucle y que los instrumentos modifican. El kick le cambia la altura, el snare repite fragmentos y el hihat la hace saltar a otro lugar.

Leyes: Conway (B3/S23), Supervivencia (B36/S23), Epidemia (B2/S) y Día y noche (B3678/S34678). La grilla está conectada por los bordes.

## Teclas

| Tecla | Qué hace |
| --- | --- |
| `ESPACIO` | play / pausa |
| `ENTER` | stop (la próxima vez arranca en la fila 1) |
| `↑` `↓` | fila de arriba o de abajo, en el mismo paso |
| `←` `→` | generación anterior o siguiente, en la misma fila y el mismo paso |
| `R` | matriz al azar |
| `L` | limpiar |
| clic / arrastre | pintar casillas |

## Dos versiones

### Web (`web/app/`)

Funciona en el navegador, sin instalar nada: todo en JavaScript con Web Audio. Tiene los mismos módulos que la versión de escritorio: leyes, instrumentos, mixer, voz y grabación (en Mezcla, un .wav estéreo; en Pistas, un .zip con un .wav por instrumento). Las tomas y las voces cargadas quedan en la pestaña mientras no se cierre o actualice.

Para probarla localmente (abrir el archivo con doble clic no funciona), correr `python web/servidor.py` y abrir `http://127.0.0.1:8765/web/app/`.

### Escritorio (Python + Pure Data)

Python (pygame) dibuja la matriz y calcula el autómata; un patch de Pure Data lleva el tempo y reproduce los samples. Se hablan por OSC.

Requisitos:

- Python 3 con las dependencias de `requirements.txt` (`pip install -r requirements.txt`).
- [Pure Data](https://puredata.info/) 0.56 vanilla, sin librerías externas.

Para correrlo: `python Sampler_Automata_Interfaz.py`. La interfaz abre Pure Data sola (con el patch oculto) y lo cierra al salir. El patch se puede mostrar desde el Mixer.

## Samples

Los samples de los instrumentos están en `samples/kick`, `samples/snare` y `samples/hihat`, y se pueden sumar otros desde el selector de cada instrumento. Funcionan mejor cortos, sin silencio al principio y sin saturar; de un estéreo se usa el canal izquierdo.

## Créditos

Este proyecto comenzó como trabajo final para la materia Laboratorio de Creación Algorítmica de la Licenciatura en Artes Electrónicas (UNTREF), a cargo de Damián Anache y Ezequiel Abregú.

Todos los samples son de [Freesound](https://freesound.org), con licencia CC0 (dominio público) o CC BY (se pueden usar y compartir nombrando al autor). Los archivos llevan nombres propios del proyecto; esta es la lista de cada uno con su origen:

| Archivo | Sonido en Freesound | Autor | Licencia |
| --- | --- | --- | --- |
| `kick/cúter.wav` | [Kick (4).wav](https://freesound.org/s/542899/) | Rippleys_Circus | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `kick/en donde más duele.wav` | [Kick 1.wav](https://freesound.org/s/611658/) | Jaywist | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `kick/hogar.wav` | [KICK_04](https://freesound.org/s/784832/) | jalastram | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `kick/idea.wav` | [Trap Kick 1](https://freesound.org/s/501553/) | muffin3k | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `kick/insmonio.wav` | [kick_astley.aif](https://freesound.org/s/612614/) | harrisonlace | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `kick/pegar.wav` | [Syn Bass Drum 1.wav](https://freesound.org/s/348052/) | InSintesi | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `kick/sueños.wav` | [BD Magneto.wav](https://freesound.org/s/699695/) | 8bitmyketison | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `snare/bebé.wav` | [po-12-snare-1.wav](https://freesound.org/s/346728/) | _def | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `snare/caja.wav` | [glitch snare](https://freesound.org/s/868139/) | OneFunnyLittleMan8 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `snare/imaginarios.wav` | [sharksnare23](https://freesound.org/s/787990/) | Dankesthours182 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `snare/llorar.wav` | [SD-21.wav](https://freesound.org/s/511249/) | AKUSTIKA | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `snare/no solo es dinero.wav` | [Snare_12.wav](https://freesound.org/s/495781/) | stool73 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `snare/oremos.wav` | [caulk_gun_14.wav](https://freesound.org/s/88548/) | movingplaid | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `snare/peso.wav` | [Foley Snare_001](https://freesound.org/s/536309/) | schattentanz_studio | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `snare/una vez ambos.wav` | [24 Jack U hybrid 3.wav](https://freesound.org/s/454632/) | Ledovsky | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `snare/vacío.wav` | [Snare - Springer](https://freesound.org/s/795310/) | spaghettiSFX | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `snare/volver.wav` | [Trap Snare 1](https://freesound.org/s/399747/) | nbmusic098 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `hihat/abrigo y caricias.wav` | [hihat closed.aif](https://freesound.org/s/13246/) | ianhall | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |
| `hihat/abrir los ojos.wav` | [lo fi hat 02.wav](https://freesound.org/s/647623/) | johnnypanic | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `hihat/adelantarse.wav` | [PUNK_hihat](https://freesound.org/s/852872/) | loyalty_ | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `hihat/ahora.wav` | [Gashasound - Hihat 1.wav](https://freesound.org/s/470916/) | gashasound | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `hihat/eternidad.wav` | [LoFi KO HiHat closed.wav](https://freesound.org/s/563669/) | Uberproduktion | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `hihat/medio tiempo.wav` | [Hat-Bright.wav](https://freesound.org/s/504929/) | Brandao38 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `hihat/noviembre.wav` | [OpenAndCloseHatAC.aif](https://freesound.org/s/812/) | bdu | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `hihat/transportes.wav` | [Closed hihat](https://freesound.org/s/207934/) | altemark | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `hihat/yo.wav` | [REAL CLOSED HAT 004.wav](https://freesound.org/s/35636/) | sandyrb | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

Gracias a todas las personas que comparten sus sonidos en Freesound.

## Licencia

El código y los patches se publican bajo la licencia GPL-3.0 (archivo `LICENSE`): se pueden usar, estudiar, modificar y compartir, siempre que lo que se haga a partir de ellos también sea libre. Los samples mantienen sus propias licencias.
