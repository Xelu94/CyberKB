# Cómo funciona un modelo de lenguaje: de la atención al escalado

## Introducción

Los grandes modelos de lenguaje se han convertido en pocos años en una de las tecnologías más comentadas. Escriben textos, traducen, resumen y responden preguntas con una fluidez que hace una década parecía lejana. Este artículo explica, sin fórmulas, las piezas que hacen posible ese comportamiento: la arquitectura transformer, el preentrenamiento, el ajuste posterior y la manera en que se mide el progreso de estos sistemas.

## Las palabras como números

Un ordenador no entiende palabras, sino números. El primer paso de cualquier modelo de lenguaje es dividir el texto en fragmentos llamados *tokens*, que pueden ser palabras completas, partes de palabras o signos de puntuación. Cada token se convierte después en un vector, una lista de cientos o miles de números que se conoce como *embedding*.

Lo interesante de estos vectores es que capturan relaciones de significado. Palabras que aparecen en contextos parecidos, como «perro» y «gato», acaban con vectores cercanos entre sí. El modelo no recibe esas relaciones de nadie: las aprende observando enormes cantidades de texto.

## El mecanismo de atención

Hasta 2017, los modelos procesaban el texto de forma secuencial, palabra a palabra, lo que dificultaba relacionar términos alejados dentro de una frase larga. El artículo que presentó la arquitectura transformer propuso una alternativa: el mecanismo de atención.

La atención permite que cada token «mire» a todos los demás tokens del texto y decida cuáles son relevantes para entenderlo. En la frase «el trofeo no cabía en la maleta porque era demasiado grande», la atención ayuda al modelo a relacionar «grande» con «trofeo» y no con «maleta».

Un transformer apila decenas de capas de atención, y cada capa tiene varias «cabezas» que se especializan en relaciones distintas: unas capturan la concordancia gramatical, otras las referencias entre pronombres y otras las relaciones temáticas. Como todos los tokens se procesan a la vez, el entrenamiento se puede repartir de forma muy eficiente entre miles de procesadores gráficos.

## Preentrenamiento: predecir la siguiente palabra

La fase más costosa es el preentrenamiento. Al modelo se le muestra una cantidad gigantesca de texto —libros, artículos, páginas web, código— y se le plantea una tarea aparentemente simple: predecir el siguiente token a partir de los anteriores.

Para acertar de forma consistente, el modelo tiene que aprender gramática, hechos sobre el mundo, estilos de escritura e incluso cierta capacidad de razonamiento. Nadie le enseña estas cosas explícitamente; emergen como efecto secundario de intentar predecir mejor.

El preentrenamiento de un modelo grande puede durar semanas o meses y requiere centros de datos con miles de aceleradores funcionando en paralelo.

## Ajuste fino y alineamiento con las preferencias humanas

Un modelo recién preentrenado sabe continuar textos, pero no necesariamente sabe mantener una conversación útil. Para eso se aplica un ajuste fino con ejemplos de instrucciones y respuestas de calidad.

Después suele añadirse una fase de aprendizaje a partir de preferencias: personas evaluadoras comparan varias respuestas del modelo a la misma pregunta e indican cuál es mejor. Con esas comparaciones se entrena el modelo para que tienda a producir respuestas más claras, más útiles y mejor estructuradas.

## Las leyes de escalado

Uno de los hallazgos más influyentes de los últimos años es que el rendimiento de estos modelos mejora de forma bastante predecible al aumentar tres factores: el número de parámetros, la cantidad de datos de entrenamiento y la capacidad de cómputo empleada. Estas relaciones, conocidas como leyes de escalado, han guiado la decisión de entrenar modelos cada vez mayores.

Investigaciones posteriores matizaron la idea: para un presupuesto de cómputo dado, conviene equilibrar tamaño del modelo y cantidad de datos, en lugar de hacer el modelo lo más grande posible con pocos datos.

## Cómo se mide el progreso: los benchmarks

Para comparar modelos se usan conjuntos de pruebas estandarizados, llamados *benchmarks*. Algunos miden conocimientos generales mediante preguntas de opción múltiple sobre decenas de materias académicas; otros evalúan la resolución de problemas matemáticos de nivel escolar o la capacidad de escribir código que supere una batería de pruebas.

Los benchmarks tienen limitaciones conocidas. Cuando un conjunto de pruebas se hace muy popular, sus preguntas pueden acabar filtrándose en los datos de entrenamiento, lo que infla los resultados. Además, muchos benchmarks se saturan: los mejores modelos alcanzan puntuaciones cercanas al máximo y la prueba deja de distinguir entre ellos. Por eso la comunidad crea continuamente pruebas nuevas y más difíciles.

## Hacer los modelos más ligeros

No todos los usos requieren el modelo más grande. Existen técnicas para reducir su tamaño y coste:

- **Cuantización:** representar los parámetros con menos bits, por ejemplo con 8 o 4 bits en lugar de 16, con una pérdida de calidad pequeña.
- **Destilación:** entrenar un modelo pequeño para que imite las respuestas de uno grande.
- **Mezcla de expertos:** dividir el modelo en submodelos especializados y activar solo algunos para cada token, lo que reduce el cómputo por consulta.

Estas técnicas permiten ejecutar modelos razonablemente capaces en un ordenador portátil o incluso en un teléfono.

## Conclusión

Detrás de la aparente magia de los modelos de lenguaje hay ideas relativamente sencillas combinadas a una escala enorme: convertir palabras en números, dejar que cada palabra atienda a las demás y entrenar durante meses para predecir la siguiente palabra. El reto de los próximos años no es solo hacerlos más grandes, sino más eficientes, más fiables en sus respuestas y mejor evaluados.
