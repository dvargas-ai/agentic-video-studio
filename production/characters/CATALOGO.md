# Catálogo de Josué, Danilo y Zule

Se genera solo con `Scripts/hornear_acciones.py`; no editar a mano. El identificador completo lleva delante el personaje: `JOSUE_`, `DANILO_` o `ZULE_` (`ZULE_FACE_ANGRY`).

360 entradas. Intensidad: `fuerza` de 0 a 1 (hasta 1,3 para exagerar). Ritmo: `ritmo`. Todo se puede combinar por capas.

## Locomoción

| Identificador | Qué hace | Quién | Duración | Repite | Notas |
|---|---|---|---|---|---|
| `WALK` | caminata | los tres | 1,08 s | sí | 0.96 m/s |
| `WALK_SLOW` | caminata lenta | los tres | 1,36 s | sí | 0.59 m/s |
| `WALK_FAST` | caminata rápida | los tres | 0,84 s | sí | 1.43 m/s |
| `WALK_BACK` | caminar hacia atrás | los tres | 1,2 s | sí | 0.58 m/s |
| `RUN` | carrera | los tres | 0,68 s | sí | 2.68 m/s |
| `RUN_PANIC` | carrera desesperada | los tres | 0,54 s | sí | 2.72 m/s |
| `WALK_COMEDIC` | caminata exagerada y teatral / caminata exagerada y saltarina | Josue, Danilo | 1,1 s | sí | pasarela: un pie delante del otro, cadera muy marcada y muñecas quebradas · 1.03 m/s |
| `IDLE` | reposo natural | los tres | 8 s | sí |  |
| `STAND` | reposo neutro | los tres | 4 s | sí |  |
| `JUMP` | salto | los tres | 1,35 s | no |  |
| `TURN_L` | giro de 90° a su izquierda | los tres | 0,9 s | no |  |
| `TURN_R` | giro de 90° a su derecha | los tres | 0,9 s | no |  |
| `STOP` | frenado en seco | los tres | 1,1 s | no |  |
| `WALK_RELAXED` | caminata relajada | Zule | 1,14 s | sí | 0.88 m/s |

## Cotidianas

| Identificador | Qué hace | Quién | Duración | Repite | Notas |
|---|---|---|---|---|---|
| `SIT_DOWN` | sentarse | los tres | 1,5 s | no | asiento a 45–50 cm; el cuerpo retrocede 16 cm y los pies se adelantan 34 cm |
| `SIT_IDLE` | sentado | los tres | 4 s | sí |  |
| `STAND_UP` | levantarse | los tres | 1,4 s | no | misma silla que SIT_DOWN |
| `CROUCH` | agacharse | los tres | 1,8 s | no |  |
| `PICK_UP` | recoger un objeto del suelo | los tres | 2,0 s | no | el objeto se engancha a la mano derecha en t = 1,0 s; está a 29 cm a su derecha y 45 cm delante |
| `HOLD_ONE` | sujetar con una mano | los tres | 4 s | sí | objeto vertical de 4–6 cm de grosor en la mano derecha |
| `HOLD_BOTH` | sujetar con ambas manos | los tres | 4 s | sí | objeto de unos 22 cm de ancho entre las palmas, delante del pecho |
| `PUSH` | empujar | los tres | 2,2 s | no | superficie vertical a unos 60 cm |
| `PULL` | jalar | los tres | 2,2 s | no | cuerda o palanca en el centro, a la altura del ombligo |
| `LIFT` | levantar un objeto pesado | los tres | 2,4 s | no | caja de unos 34 cm de ancho en el suelo, 38 cm por delante |
| `USE_TOOL` | usar una herramienta | los tres | 1,0 s | sí | martillar; mango en la mano derecha |
| `LOOK_AROUND` | mirar alrededor | los tres | 3,4 s | no |  |
| `CROSS_ARMS` | cruzar los brazos | los tres | 3,0 s | no |  |
| `POINT` | señalar | los tres | 1,8 s | no | señala al frente; gira al personaje hacia lo señalado |
| `WAVE` | saludar | los tres | 2,0 s | no |  |
| `NO` | negar con la cabeza | los tres | 1,4 s | no |  |
| `YES` | afirmar con la cabeza | los tres | 1,3 s | no |  |

## Reacciones

| Identificador | Qué hace | Quién | Duración | Repite | Notas |
|---|---|---|---|---|---|
| `REACTION_SCARE` | susto | los tres | 1,5 s | no |  |
| `REACTION_SURPRISE` | sorpresa | los tres | 1,7 s | no | se lleva la mano a la boca |
| `REACTION_ANGRY` | enojo | los tres | 1,9 s | no | pisotón en t = 0,55 s |
| `REACTION_FRUSTRATED` | frustración | los tres | 2,2 s | no |  |
| `REACTION_DESPERATE` | desesperación | los tres | 2,6 s | no |  |
| `REACTION_CONFUSED` | confusión | los tres | 2,4 s | no | se rasca la cabeza |
| `REACTION_CELEBRATE` | celebración | los tres | 1,9 s | no |  |
| `REACTION_CRY` | llanto | los tres | 3,0 s | no |  |
| `REACTION_LAUGH` | risa | los tres | 2,6 s | no | se agarra la barriga |
| `REACTION_PANIC` | pánico | los tres | 2,0 s | no |  |
| `REACTION_SHAME` | vergüenza | los tres | 2,4 s | no | se rasca la nuca |
| `REACTION_PAIN` | dolor | los tres | 2,0 s | no | golpe en el estómago |
| `FALL` | caída controlada de culo | los tres | 2,6 s | no | queda sentado en el suelo; toca suelo en t = 0,62 s |
| `GET_UP` | levantarse del suelo | los tres | 2,2 s | no | después de FALL; empieza en esa misma postura |
| `STUMBLE` | perder el equilibrio | los tres | 2,2 s | no |  |
| `REACTION_SHOCK` | reacción exagerada de comedia | los tres | 2,4 s | no |  |

## Gestos

| Identificador | Qué hace | Quién | Duración | Repite | Notas |
|---|---|---|---|---|---|
| `EXPLAIN` | explicar con las manos | los tres | 3,2 s | sí |  |
| `ARGUE` | discutir | los tres | 2,4 s | sí |  |
| `ARMS_UP` | levantar los brazos | los tres | 1,8 s | no |  |
| `SHRUG` | encogerse de hombros | los tres | 1,7 s | no |  |
| `HANDS_HEAD` | manos a la cabeza | los tres | 2,2 s | no |  |
| `COVER_FACE` | taparse la cara | los tres | 2,4 s | no |  |
| `ACCUSE` | señalar acusatoriamente | los tres | 2,0 s | no |  |
| `TALK` | gesticular conversando | los tres | 4,0 s | sí |  |
| `CLAP` | aplaudir | los tres | 0,5 s | sí |  |
| `DANCE` | bailar | los tres | 2,0 s | sí | en el sitio; el talón del lado que descarga se levanta en cada tiempo fuerte |
| `HANDS_HIPS` | manos en la cintura | los tres | 4 s | sí |  |
| `WHISTLE_OFF` | disimular silbando | los tres | 2,8 s | sí | manos a la espalda |

## Poses fijas

| Identificador | Qué hace | Quién | Duración | Repite | Notas |
|---|---|---|---|---|---|
| `POSE_SIT` | sentado | los tres | — | sí |  |
| `POSE_CROUCH` | agachado | los tres | — | sí |  |
| `POSE_CROSS_ARMS` | brazos cruzados | los tres | — | sí |  |
| `POSE_HANDS_HEAD` | manos a la cabeza | los tres | — | sí |  |
| `POSE_COVER_FACE` | cara tapada | los tres | — | sí |  |
| `POSE_POINT` | señalando | los tres | — | sí | señala al frente; gira al personaje hacia lo señalado |
| `POSE_SHRUG` | hombros encogidos | los tres | — | sí |  |
| `POSE_ARMS_UP` | brazos en alto | los tres | — | sí |  |
| `POSE_HOLD_ONE` | objeto en una mano | los tres | — | sí | objeto vertical de 4–6 cm de grosor en la mano derecha |
| `POSE_HOLD_BOTH` | objeto con las dos manos | los tres | — | sí | objeto de unos 22 cm de ancho entre las palmas, delante del pecho |
| `POSE_HIPS` | manos en la cintura | los tres | — | sí |  |
| `POSE_BEHIND` | manos a la espalda | los tres | — | sí | manos a la espalda |
| `POSE_FALLEN` | sentado en el suelo | los tres | — | sí | queda sentado en el suelo; toca suelo en t = 0,62 s |
| `POSE_SCARED` | encogido de susto | los tres | — | sí |  |
| `POSE_SHAME` | mano en la nuca | los tres | — | sí | se rasca la nuca |
| `POSE_PUSH` | empujando | los tres | — | sí | superficie vertical a unos 60 cm |

## Manos

| Identificador | Qué hace | Quién | Duración | Repite | Notas |
|---|---|---|---|---|---|
| `HAND_REST` | reposo | los tres | — | sí | mano L, R o LR |
| `HAND_FLAT` | extendida | los tres | — | sí | mano L, R o LR |
| `HAND_OPEN` | abierta | los tres | — | sí | mano L, R o LR |
| `HAND_FIST` | puno | los tres | — | sí | mano L, R o LR |
| `HAND_POINT` | senalar | los tres | — | sí | mano L, R o LR |
| `HAND_THUMB_UP` | pulgar arriba | los tres | — | sí | mano L, R o LR |
| `HAND_GRIP` | cilindro | los tres | — | sí | mano L, R o LR |
| `HAND_PINCH` | pinza | los tres | — | sí | mano L, R o LR |
| `HAND_TOOL` | herramienta | los tres | — | sí | mano L, R o LR |
| `HAND_CLOTH` | tela | los tres | — | sí | mano L, R o LR |
| `HAND_PALM` | palma | los tres | — | sí | mano L, R o LR |
| `HAND_GESTURE` | gesto | los tres | — | sí | mano L, R o LR |
| `HAND_CLAW` | garra | los tres | — | sí | mano L, R o LR |
| `HAND_DELICATE` | delicada | los tres | — | sí | mano L, R o LR |
| `HAND_HIP` | cadera | los tres | — | sí | mano L, R o LR |

## Expresiones

| Identificador | Qué hace | Quién | Duración | Repite | Notas |
|---|---|---|---|---|---|
| `FACE_NEUTRAL` | neutral | los tres | — | sí |  |
| `FACE_SERIOUS` | seriedad | los tres | — | sí |  |
| `FACE_HAPPY` | felicidad | los tres | — | sí |  |
| `FACE_SMILE` | sonrisa leve | los tres | — | sí |  |
| `FACE_SMILE_BIG` | sonrisa amplia | los tres | — | sí |  |
| `FACE_SAD` | tristeza | los tres | — | sí |  |
| `FACE_CRY` | llanto | los tres | — | sí |  |
| `FACE_ANGRY` | enojo | los tres | — | sí |  |
| `FACE_FURIOUS` | furia | los tres | — | sí |  |
| `FACE_SURPRISE` | sorpresa | los tres | — | sí |  |
| `FACE_FEAR` | miedo | los tres | — | sí |  |
| `FACE_PANIC` | pánico | los tres | — | sí |  |
| `FACE_CONFUSED` | confusión | los tres | — | sí |  |
| `FACE_DISGUST` | disgusto | los tres | — | sí |  |
| `FACE_SHAME` | vergüenza | los tres | — | sí |  |
| `FACE_PAIN` | dolor | los tres | — | sí |  |
| `FACE_LAUGH` | risa | los tres | — | sí |  |
| `FACE_SCREAM` | grito | los tres | — | sí |  |
| `FACE_DISAPPROVE` | mirada de desaprobación | los tres | — | sí |  |
| `FACE_JUDGE` | mirada de juicio | los tres | — | sí |  |
| `FACE_DISBELIEF` | incredulidad | los tres | — | sí |  |
| `FACE_AWKWARD` | incomodidad | los tres | — | sí |  |
| `FACE_DESPERATE` | desesperación | los tres | — | sí |  |
| `FACE_REGRET` | arrepentimiento | los tres | — | sí |  |
| `FACE_LOST` | mirada perdida | los tres | — | sí |  |
| `FACE_DUMB` | estupidez o despiste | los tres | — | sí |  |
| `FACE_SMUG` | sonrisa de satisfacción | los tres | — | sí |  |
| `FACE_EVIL` | sonrisa maliciosa | los tres | — | sí |  |
| `FACE_SUSPICIOUS` | cara de sospecha | los tres | — | sí |  |
| `FACE_WTF` | «¿qué coño acaba de pasar?» | los tres | — | sí |  |
| `FACE_INNOCENT` | disimular tras cometer una estupidez | los tres | — | sí |  |
