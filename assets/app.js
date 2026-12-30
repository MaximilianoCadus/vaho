// Catálogo VAHO: lee data/catalogo.json (generado desde la planilla) y arma la página y el pedido.
const PERFILES = {
  fresco: ["fresco", "cítrico", "marino", "herbal", "verde", "ligero", "limpio", "jengibre", "lavanda"],
  dulce: ["dulce", "vainilla", "caramelo", "cacao", "miel", "cremoso", "canela"],
  amaderado: ["amaderado", "especiado", "cálido", "tabaco", "intenso", "seco"],
  frutal: ["frutal", "tropical", "coco", "higo", "floral", "rosas"],
};
// Cuánto tira cada nota hacia el día y el calor, o hacia la noche y el frío
const DE_DIA = ["cítrico", "marino", "fresco", "verde", "ligero", "limpio", "tropical", "coco", "higo", "frutal", "jengibre", "herbal", "lavanda"];
const DE_NOCHE = ["vainilla", "caramelo", "cacao", "miel", "tabaco", "canela", "especiado", "cálido", "intenso", "dulce", "cremoso", "amaderado", "rosas", "seco"];
const MOMENTOS = {
  dia: { ficha: "El día y el calor", corto: "Para el día" },
  noche: { ficha: "La noche y los días frescos", corto: "Para la noche" },
  siempre: { ficha: "Día y noche, todo el año", corto: "Para todo momento" },
};
const PREGUNTAS = [
  { campo: "para", texto: "¿Para quién es?", opciones: [["Masculino", "Para un hombre"], ["Femenino", "Para una mujer"], ["", "Me da igual"]] },
  { campo: "momento", texto: "¿Cuándo lo vas a usar más?", opciones: [["dia", "De día"], ["noche", "De noche"], ["siempre", "En cualquier momento"]] },
  { campo: "gusto", texto: "¿Qué aromas te gustan más?", opciones: [["fresco", "Frescos y cítricos"], ["dulce", "Dulces, tipo vainilla o caramelo"], ["amaderado", "Amaderados y especiados"], ["frutal", "Frutales"]] },
];
const ENTREGAS = ["Retiro en Rosario", "Cadetería en Rosario", "Correo al resto del país"];
const PAGOS = ["Efectivo", "Transferencia", "Tarjeta"];
const MARCAS_A_LA_VISTA = 12;

const RUTA_MARCA = document.body.dataset.ruta; // solo en las páginas por marca
const tituloInicial = RUTA_MARCA ? document.title : "VAHO | Decants y perfumes en Rosario";
const estado = { genero: "", perfil: "", todasLasMarcas: false, pdf: false };
let config = {};
let datos = { decants: [], botellas: [] };
let productos = new Map(); // clave -> { tipo, marca, perfume, ml, precio }
let pedido = { items: {}, entrega: "", pago: "" };

const $ = (id) => document.getElementById(id);
const pesos = (n) => "$" + Math.round(n).toLocaleString("es-AR");
const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
const el = (tag, clase, texto) => {
  const n = document.createElement(tag);
  if (clase) n.className = clase;
  if (texto !== undefined) n.textContent = texto;
  return n;
};
const boton = (clase, texto, etiqueta, alTocar) => {
  const b = el("button", clase, texto);
  b.type = "button";
  if (etiqueta) b.setAttribute("aria-label", etiqueta);
  b.addEventListener("click", alTocar);
  return b;
};

function linkWhatsApp(mensaje) {
  if (config.whatsapp_numero) {
    return `https://wa.me/${config.whatsapp_numero}?text=${encodeURIComponent(mensaje)}`;
  }
  return config.whatsapp_link;
}

/* ---------- Pedido ---------- */

const claveDecant = (d, ml) => `d${ml}|${d.marca}|${d.perfume}`;
const claveBotella = (b) => `b|${b.marca}|${b.perfume}`;

function cargarProductos() {
  datos.decants.filter((d) => d.stock).forEach((d) => {
    [[5, d.p5], [10, d.p10]].forEach(([ml, precio]) => {
      if (precio) productos.set(claveDecant(d, ml), { tipo: "decant", marca: d.marca, perfume: d.perfume, ml, precio });
    });
  });
  datos.botellas.forEach((b) =>
    productos.set(claveBotella(b), { tipo: "botella", marca: b.marca, perfume: b.perfume, precio: b.precio }));
}

// El pedido queda guardado en el navegador. Se guardan solo las cantidades: los precios salen siempre del catálogo.
function leerPedido() {
  try {
    const g = JSON.parse(localStorage.getItem("vaho-pedido"));
    if (!g || typeof g.items !== "object") return;
    Object.entries(g.items || {}).forEach(([k, n]) => {
      if (productos.has(k) && Number.isInteger(n) && n > 0) pedido.items[k] = Math.min(n, 99);
    });
    if (ENTREGAS.includes(g.entrega)) pedido.entrega = g.entrega;
    if (PAGOS.includes(g.pago)) pedido.pago = g.pago;
  } catch { /* sin almacenamiento: el pedido dura lo que dura la visita */ }
}
function guardarPedido() {
  try { localStorage.setItem("vaho-pedido", JSON.stringify(pedido)); } catch { /* idem */ }
}

const escalas = () => [...(config.sets || [])].sort((a, b) => a.desde - b.desde);

function cuentas() {
  const c = { decants: 0, botellas: 0, subtotal: 0, montoBotellas: 0 };
  Object.entries(pedido.items).forEach(([k, n]) => {
    const p = productos.get(k);
    if (p.tipo === "decant") { c.decants += n; c.subtotal += n * p.precio; }
    else { c.botellas += n; c.montoBotellas += n * p.precio; }
  });
  c.porcentaje = escalas().filter((s) => c.decants >= s.desde).at(-1)?.descuento || 0;
  c.proxima = escalas().find((s) => c.decants < s.desde);
  c.descuento = Math.round(c.subtotal * c.porcentaje / 100);
  c.montoDecants = c.subtotal - c.descuento;
  c.sena = Math.round(c.montoBotellas / 2);
  c.total = c.montoDecants + c.montoBotellas;
  return c;
}

function cambiar(clave, delta) {
  const n = Math.min((pedido.items[clave] || 0) + delta, 99);
  if (n > 0) pedido.items[clave] = n;
  else delete pedido.items[clave];
  const p = productos.get(clave);
  $("anuncio").textContent = `${p.perfume}${p.ml ? ` ${p.ml} ml` : ""}: ${Math.max(n, 0)} en tu pedido`;
  guardarPedido();
  refrescar();
}

const textoProxima = (c) => c.proxima
  ? `${c.porcentaje ? "con" : "Sumá"} ${c.proxima.desde - c.decants} más, ${c.proxima.descuento}%${c.porcentaje ? "" : " off"}` : "";

function refrescar() {
  document.querySelectorAll("[data-clave]").forEach((n) => pintarContador(n));
  const c = cuentas();
  const barra = $("barra-pedido");
  const hay = c.decants + c.botellas > 0;
  barra.hidden = !hay;
  document.body.classList.toggle("con-pedido", hay);
  $("bp-cantidad").textContent = [
    c.decants && plural(c.decants, "decant", "decants"),
    c.botellas && plural(c.botellas, "botella", "botellas"),
  ].filter(Boolean).join(" + ");
  $("bp-aviso").textContent = [c.porcentaje && `${c.porcentaje}% off`, c.decants && textoProxima(c)].filter(Boolean).join(" · ");
  $("bp-total").textContent = pesos(c.total);
  document.querySelectorAll("[data-pie-pedido]").forEach((n) => { n.hidden = !hay; });
  document.querySelectorAll("[data-ver-pedido]").forEach((n) => {
    n.textContent = `Ver pedido (${c.decants + c.botellas}) · ${pesos(c.total)}`;
  });
  pintarPedido(c);
  if (!hay && $("pedido").open) $("pedido").close();
}

// Botón "+ " que se convierte en "− 1 +" cuando el producto está en el pedido.
function contador(clave, etiqueta, precio) {
  const n = el("div", "contador");
  n.dataset.clave = clave;
  n.dataset.etiqueta = etiqueta;
  n.dataset.precio = precio;
  pintarContador(n);
  return n;
}
function pintarContador(n) {
  const { clave, etiqueta, precio } = n.dataset;
  const cant = pedido.items[clave] || 0;
  if (n.dataset.cant === String(cant)) return;
  const conFoco = n.contains(document.activeElement);
  const antes = n.dataset.cant;
  n.dataset.cant = cant;
  const p = productos.get(clave);
  const nombre = `${p.marca} ${p.perfume}${p.ml ? ` de ${p.ml} ml` : ""}`;
  n.classList.toggle("activo", cant > 0);
  if (!cant) {
    const b = boton("sumar", undefined, `Sumar ${nombre} al pedido, ${pesos(precio)}`, () => cambiar(clave, 1));
    b.append(el("span", "tam", etiqueta), el("b", "", pesos(precio)), el("i", "", "+"));
    n.replaceChildren(b);
  } else {
    const medio = el("span", "cant");
    medio.append(el("b", "", String(cant)), document.createTextNode(` × ${etiqueta || pesos(precio)}`));
    n.replaceChildren(
      boton("menos", "−", `Quitar uno de ${nombre}`, () => cambiar(clave, -1)),
      medio,
      boton("mas", "+", `Sumar otro ${nombre}`, () => cambiar(clave, 1)));
  }
  if (conFoco) (n.querySelector(Number(antes) > cant ? ".menos" : ".mas") || n.querySelector("button")).focus();
}

function pintarPedido(c) {
  const lineas = $("lineas");
  const foco = document.activeElement?.dataset?.foco;
  const grupo = (tipo, titulo) => {
    const filas = Object.entries(pedido.items).filter(([k]) => productos.get(k).tipo === tipo);
    if (!filas.length) return [];
    const caja = el("div", "grupo-pedido");
    caja.append(el("h3", "", titulo));
    filas.forEach(([k, n]) => {
      const p = productos.get(k);
      const fila = el("div", "linea");
      const nombre = el("div", "nombre");
      nombre.append(el("strong", "", p.perfume), el("small", "", p.marca + (p.ml ? ` · ${p.ml} ml` : "")));
      const pasos = el("div", "pasos-cant");
      const menos = boton("", "−", `Quitar uno de ${p.perfume}`, () => cambiar(k, -1));
      const mas = boton("", "+", `Sumar otro ${p.perfume}`, () => cambiar(k, 1));
      menos.dataset.foco = `-${k}`;
      mas.dataset.foco = `+${k}`;
      pasos.append(menos, el("span", "", String(n)), mas);
      fila.append(nombre, pasos, el("span", "importe", pesos(n * p.precio)));
      caja.append(fila);
    });
    return [caja];
  };
  lineas.replaceChildren(...grupo("decant", "Decants"), ...grupo("botella", "Botellas por encargue"));
  if (foco) [...lineas.querySelectorAll("[data-foco]")].find((b) => b.dataset.foco === foco)?.focus();

  $("empujon").hidden = !(c.decants && c.proxima);
  $("empujon").textContent = c.proxima
    ? `Sumá ${plural(c.proxima.desde - c.decants, "decant", "decants")} más y tenés ${c.proxima.descuento}% off en todos los decants.` : "";

  const renglones = [];
  if (c.descuento) renglones.push(["Subtotal", pesos(c.subtotal + c.montoBotellas)], [`Set de decants (${c.porcentaje}% off)`, "−" + pesos(c.descuento)]);
  renglones.push(["Total", pesos(c.total), "total"]);
  if (c.sena) renglones.push(["Seña de las botellas (50%)", pesos(c.sena)]);
  $("cuentas").replaceChildren(...renglones.map(([t, v, clase]) => {
    const r = el("div", clase);
    r.append(el("dt", "", t), el("dd", "", v));
    return r;
  }));
  $("enviar").href = linkWhatsApp(mensajePedido(c));
}

function mensajePedido(c) {
  const filas = (tipo) => Object.entries(pedido.items)
    .map(([k, n]) => [productos.get(k), n])
    .filter(([p]) => p.tipo === tipo)
    .map(([p, n]) => `• ${n} x ${p.marca} ${p.perfume}${p.ml ? ` ${p.ml} ml` : ""}: ${pesos(n * p.precio)}`);
  const m = ["Hola! Quiero hacer este pedido:"];
  if (c.decants) m.push("", "*Decants*", ...filas("decant"));
  if (c.descuento) m.push(`Descuento por set (${c.porcentaje}%): -${pesos(c.descuento)}`);
  if (c.botellas) m.push("", "*Botellas por encargue*", ...filas("botella"));
  m.push("", `*Total: ${pesos(c.total)}*`);
  if (c.sena) m.push(`Seña de las botellas (50%): ${pesos(c.sena)}`);
  if (pedido.entrega || pedido.pago) m.push("");
  if (pedido.entrega) m.push(`Entrega: ${pedido.entrega}`);
  if (pedido.pago) m.push(`Pago: ${pedido.pago}`);
  return m.join("\n");
}

function armarOpciones(id, campo, valores) {
  $(id).replaceChildren(...valores.map((v) => {
    const l = el("label");
    const i = el("input");
    i.type = "radio";
    i.name = campo;
    i.value = v;
    i.checked = pedido[campo] === v;
    i.addEventListener("change", () => {
      pedido[campo] = v;
      guardarPedido();
      pintarPedido(cuentas());
    });
    l.append(i, el("span", "", v));
    return l;
  }));
}

/* ---------- Catálogo ---------- */

function perfilesDe(notas) {
  const n = notas.toLowerCase();
  return Object.keys(PERFILES).filter((p) => PERFILES[p].some((palabra) => n.includes(palabra)));
}

const separarNotas = (d) => d.notas.toLowerCase().split(",").map((n) => n.trim()).filter(Boolean);

function momentoDe(d) {
  const peso = (n) => (n === "dulce" ? 1.5 : 1);
  const suma = (lista) => separarNotas(d).filter((n) => lista.includes(n)).reduce((t, n) => t + peso(n), 0);
  const saldo = suma(DE_DIA) - suma(DE_NOCHE);
  return saldo > 1 ? "dia" : saldo < -1 ? "noche" : "siempre"; // solo se define si es claro
}

const rutaFicha = (d) => `/decants/${d.slug}/`;

// Link real a la página del perfume; con un toque normal se abre la ficha sin recargar.
function linkFicha(d, clase) {
  const a = el("a", clase);
  a.href = (estado.pdf ? config.pages_url : "") + rutaFicha(d);
  a.addEventListener("click", (e) => {
    if (e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault();
    abrirFicha(d);
  });
  return a;
}

function preciosDe(d) {
  const precios = el("div", "precios");
  if (d.stock) {
    precios.append(contador(claveDecant(d, 5), "5 ml", d.p5));
    if (d.p10) precios.append(contador(claveDecant(d, 10), "10 ml", d.p10));
  } else {
    precios.append(el("span", "etiqueta", "Sin stock"));
    const avisar = el("a", "enlace", "Avisame cuando vuelva");
    avisar.href = linkWhatsApp(`Hola! Avisame cuando vuelva el decant de ${d.marca} ${d.perfume}.`);
    avisar.target = "_blank";
    avisar.rel = "noopener";
    precios.append(avisar);
  }
  return precios;
}

function tarjeta(d) {
  const t = el("article", "tarjeta" + (d.stock ? "" : " agotado"));
  const link = linkFicha(d, "a-ficha");
  const foto = el("div", "foto");
  if (d.foto) {
    const img = el("img");
    img.src = "/" + d.foto;
    img.alt = `Frasco de ${d.marca} ${d.perfume}`;
    img.loading = estado.pdf ? "eager" : "lazy";
    img.width = 375;
    img.height = 500;
    foto.append(img);
  } else {
    const placa = el("div", "placa");
    placa.append(el("span", "", "VAHO"), el("small", "", d.perfume));
    foto.append(placa);
  }
  const info = el("div", "info");
  info.append(el("span", "marca-p", d.marca), el("h3", "", d.perfume), el("p", "notas", d.notas));
  link.append(foto, info);
  t.append(link, preciosDe(d));
  return t;
}

/* ---------- Ficha de cada perfume ---------- */

function parecidos(d) {
  const notas = separarNotas(d);
  const puntos = (x) =>
    2 * separarNotas(x).filter((n) => notas.includes(n)).length +
    perfilesDe(x.notas).filter((p) => perfilesDe(d.notas).includes(p)).length +
    (momentoDe(x) === momentoDe(d) ? 1 : 0);
  return datos.decants
    .filter((x) => x !== d && x.stock && (x.genero === d.genero || [x.genero, d.genero].includes("Unisex")))
    .map((x) => [puntos(x), x]).sort((a, b) => b[0] - a[0]).slice(0, 3).map(([, x]) => x);
}

function filaPerfume(d, detalle) {
  const a = linkFicha(d, "fila-perfume");
  if (d.foto) {
    const img = el("img");
    img.src = "/" + d.foto;
    img.alt = "";
    a.append(img);
  }
  const texto = el("span", "texto");
  texto.append(el("small", "", d.marca), el("strong", "", d.perfume), el("span", "", d.notas));
  if (detalle) texto.append(el("em", "", detalle));
  a.append(texto);
  return a;
}

function pintarFicha(d) {
  const nombre = el("h2", "", d.perfume);
  nombre.id = "ficha-nombre";
  nombre.tabIndex = -1;
  const partes = [];
  if (d.foto) {
    const foto = el("div", "foto-ficha");
    const img = el("img");
    img.src = "/" + d.foto.replace("fotos/", "fotos/hd/");
    img.addEventListener("error", () => { img.src = "/" + d.foto; }, { once: true });
    img.alt = `Frasco de ${d.marca} ${d.perfume}`;
    foto.append(img);
    partes.push(foto);
  }
  const datosFicha = el("dl", "datos");
  [["Notas", d.notas], ["Va bien para", MOMENTOS[momentoDe(d)].ficha], ["Género", d.genero]].forEach(([t, v]) => {
    const r = el("div");
    r.append(el("dt", "", t), el("dd", "", v));
    datosFicha.append(r);
  });
  partes.push(el("p", "marca-p", d.marca), nombre, datosFicha, preciosDe(d));
  const primera = escalas()[0];
  if (d.stock && primera) partes.push(el("p", "aviso-set", `Llevando ${primera.desde} decants tenés ${primera.descuento}% off. Podés combinar perfumes y tamaños.`));
  const similares = parecidos(d);
  if (similares.length) {
    const caja = el("div", "parecidos");
    caja.append(el("h3", "", "Si te gusta, mirá también"), ...similares.map((x) => filaPerfume(x)));
    partes.push(caja);
  }
  $("ficha-cuerpo").replaceChildren(...partes);
  $("ficha-cuerpo").scrollTop = 0;
  $("compartir").textContent = "Compartir";
  $("compartir").onclick = () => compartir(d);
  if (!$("ficha").open) $("ficha").showModal();
  nombre.focus({ preventScroll: true });
  document.title = `Decant ${d.perfume} de ${d.marca} | VAHO`;
}

// La dirección cambia al abrir una ficha, así el link se puede copiar y el botón Atrás la cierra.
function abrirFicha(d) {
  history.pushState({ saltos: (history.state?.saltos || 0) + 1 }, "", rutaFicha(d));
  pintarFicha(d);
}
const fichaDeLaRuta = () => {
  const slug = location.pathname.match(/^\/decants\/([^/]+)/)?.[1];
  return slug && datos.decants.find((d) => d.slug === slug);
};
function seguirRuta() {
  // Al volver a la página de una marca después de recargar una ficha, hay que cargarla de nuevo
  if (/^\/(marcas|perfumes-arabes)\//.test(location.pathname) && location.pathname !== RUTA_MARCA) return location.reload();
  const d = fichaDeLaRuta();
  if (d) pintarFicha(d);
  else if ($("ficha").open) $("ficha").close();
}
function alCerrarFicha() {
  document.title = tituloInicial;
  if (!fichaDeLaRuta()) return; // se cerró con el botón Atrás
  const saltos = history.state?.saltos || 0;
  if (saltos) history.go(-saltos);
  else history.replaceState(null, "", "/");
}

async function compartir(d) {
  const url = config.pages_url + rutaFicha(d);
  if (navigator.share) {
    try { await navigator.share({ title: `${d.perfume}, ${d.marca}`, url }); } catch { /* canceló */ }
    return;
  }
  try {
    await navigator.clipboard.writeText(url);
    $("compartir").textContent = "Link copiado";
  } catch { window.prompt("Copiá el link:", url); }
}

/* ---------- Guía para elegir ---------- */

let respuestas = {};
let paso = 0;

function recomendar({ para, momento, gusto }) {
  const puntos = (d) => {
    const aroma = separarNotas(d).reduce((t, n, i) => t + (PERFILES[gusto].includes(n) ? 3 - i * 0.5 : 0), 0);
    const m = momentoDe(d);
    const uso = momento === "siempre" ? (m === "siempre" ? 2 : 0) : m === momento ? 3 : m === "siempre" ? 1.5 : -8;
    return (aroma ? aroma : -3) + uso + (para && d.genero === para ? 0.5 : 0);
  };
  return datos.decants
    .filter((d) => d.stock && (!para || d.genero === para || d.genero === "Unisex"))
    .map((d) => [puntos(d), d]).sort((a, b) => b[0] - a[0]).slice(0, 3).map(([, d]) => d);
}

function abrirGuia() {
  respuestas = {};
  paso = 0;
  pintarGuia();
  if (!$("guia").open) $("guia").showModal();
}

// vaho.com.ar/#elegir abre la guía directo (sirve para las historias)
function guiaDesdeLink() {
  if (location.hash !== "#elegir") return;
  history.replaceState(history.state, "", location.pathname + location.search);
  abrirGuia();
}

function pintarGuia() {
  const cuerpo = $("guia-cuerpo");
  const titulo = el("h2", "");
  titulo.id = "guia-titulo";
  titulo.tabIndex = -1;
  $("guia-volver").hidden = paso === 0;
  if (paso < PREGUNTAS.length) {
    const p = PREGUNTAS[paso];
    titulo.textContent = p.texto;
    const lista = el("div", "respuestas");
    p.opciones.forEach(([valor, texto]) => lista.append(boton("", texto, "", () => {
      respuestas[p.campo] = valor;
      paso += 1;
      pintarGuia();
    })));
    cuerpo.replaceChildren(el("p", "paso", `${paso + 1} de ${PREGUNTAS.length}`), titulo, lista);
  } else {
    const elegidos = recomendar(respuestas);
    titulo.textContent = "Nuestra sugerencia";
    const claves = elegidos.map((d) => claveDecant(d, 5));
    const subtotal = elegidos.reduce((t, d) => t + d.p5, 0);
    const desc = escalas().filter((s) => elegidos.length >= s.desde).at(-1)?.descuento || 0;
    const sumar = boton("enviar", `Sumar los ${elegidos.length} de 5 ml · ${pesos(subtotal * (1 - desc / 100))}`, "", () => {
      claves.forEach((k) => { pedido.items[k] = pedido.items[k] || 1; });
      guardarPedido();
      refrescar();
      $("guia").close();
      $("pedido").showModal();
    });
    cuerpo.replaceChildren(
      el("p", "paso", "Según lo que elegiste"), titulo,
      ...elegidos.map((d) => filaPerfume(d, MOMENTOS[momentoDe(d)].corto)),
      sumar,
      ...(desc ? [el("p", "aviso-set", `Ya incluye el ${desc}% off por llevar ${elegidos.length} decants. Por separado suman ${pesos(subtotal)}.`)] : []),
      boton("enlace", "Empezar de nuevo", "", abrirGuia));
  }
  cuerpo.scrollTop = 0;
  if ($("guia").open) titulo.focus();
}

function pintarDecants() {
  const grilla = $("grilla-decants");
  const lista = datos.decants
    .filter((d) => !estado.genero || d.genero === estado.genero || d.genero === "Unisex")
    .filter((d) => !estado.perfil || perfilesDe(d.notas).includes(estado.perfil))
    .sort((a, b) => (b.stock - a.stock) || (!!b.foto - !!a.foto));
  grilla.replaceChildren(...lista.map(tarjeta));
  if (!lista.length) grilla.append(el("p", "vacio", "No hay decants con ese filtro."));
}

const sinAcentos = (t) => t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");

function filaBotella(b) {
  if (estado.pdf) { // en el PDF cada botella es un link a WhatsApp
    const a = el("a", "item");
    a.href = linkWhatsApp(`Hola! Quiero encargar ${b.marca} ${b.perfume}.`);
    a.append(el("span", "nombre", b.perfume), el("span", "puntos"), el("span", "valor", pesos(b.precio)));
    return a;
  }
  const fila = el("div", "item");
  fila.append(el("span", "nombre", b.perfume), contador(claveBotella(b), "", b.precio));
  return fila;
}

function pintarBotellas() {
  const palabras = sinAcentos($("buscar").value.trim()).split(/\s+/).filter(Boolean);
  const g = $("f-genero").value;
  const s = $("f-segmento").value;
  const filtradas = datos.botellas.filter((b) => {
    const texto = sinAcentos(`${b.marca} ${b.perfume}`);
    return palabras.every((p) => texto.includes(p)) &&
      (!g || b.genero === g || b.genero === "Unisex") && (!s || b.segmento === s);
  });
  const porMarca = new Map();
  filtradas.forEach((b) => {
    if (!porMarca.has(b.marca)) porMarca.set(b.marca, []);
    porMarca.get(b.marca).push(b);
  });
  let marcas = [...porMarca.entries()];
  const recortar = !estado.pdf && !estado.todasLasMarcas && !palabras.length && marcas.length > MARCAS_A_LA_VISTA;
  const total = marcas.length;
  if (recortar) marcas = marcas.sort((a, b) => b[1].length - a[1].length).slice(0, MARCAS_A_LA_VISTA);
  else marcas.sort((a, b) => a[0].localeCompare(b[0], "es"));
  $("lista-botellas").replaceChildren(...marcas.map(([marca, items]) => {
    const grupo = el("details", "grupo");
    grupo.open = estado.pdf || (palabras.length > 0 && filtradas.length <= 60);
    const cabeza = el("summary");
    cabeza.append(el("h3", "", marca), el("span", "cuantos", String(items.length)));
    grupo.append(cabeza);
    // Las filas se arman recién al abrir la marca: la página carga más liviana
    const llenar = () => { if (grupo.children.length === 1) grupo.append(...items.map(filaBotella)); };
    if (grupo.open) llenar();
    else grupo.addEventListener("toggle", llenar, { once: true });
    return grupo;
  }));
  $("ver-marcas").hidden = !recortar;
  $("ver-marcas").textContent = `Ver las ${total} marcas`;
  $("sin-resultados").hidden = filtradas.length > 0;
  $("wa-buscar").href = linkWhatsApp(`Hola! Busco este perfume: ${$("buscar").value.trim()}`);
}

// Páginas por marca: los precios ya vienen escritos (así los lee Google) y acá se convierten en botones del pedido.
function activarMarca() {
  document.querySelectorAll("[data-decant]").forEach((n) => {
    const d = datos.decants.find((x) => x.slug === n.dataset.decant);
    if (d) n.replaceWith(tarjeta(d));
  });
  const activar = (caja) => caja.querySelectorAll("[data-botella]").forEach((n) => {
    const clave = `b|${n.dataset.botella}`;
    if (productos.has(clave)) n.lastElementChild.replaceWith(contador(clave, "", productos.get(clave).precio));
  });
  document.querySelectorAll(".genero").forEach(activar);
  document.querySelectorAll("details.grupo").forEach((g) => {
    if (g.open) activar(g);
    else g.addEventListener("toggle", () => activar(g), { once: true });
  });
}

function conectarCatalogo() {
  document.querySelectorAll(".chips").forEach((grupo) => {
    grupo.addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      grupo.querySelectorAll("button").forEach((x) => {
        x.classList.toggle("activo", x === b);
        x.setAttribute("aria-pressed", x === b);
      });
      estado[grupo.dataset.filtro] = b.dataset.valor;
      pintarDecants();
    });
  });
  ["buscar", "f-genero", "f-segmento"].forEach((id) => $(id).addEventListener("input", pintarBotellas));
  $("ver-marcas").addEventListener("click", () => {
    estado.todasLasMarcas = true;
    pintarBotellas();
    $("lista-botellas").querySelector("summary").focus({ preventScroll: true });
  });
}

function conectar() {
  document.querySelectorAll("dialog").forEach((dialogo) => {
    dialogo.querySelector("[data-cerrar]").addEventListener("click", () => dialogo.close());
    dialogo.addEventListener("click", (e) => { if (e.target === dialogo) dialogo.close(); });
  });
  document.querySelectorAll("#barra-pedido, [data-ver-pedido]").forEach((b) =>
    b.addEventListener("click", () => $("pedido").showModal()));
  document.querySelectorAll("[data-abrir-guia]").forEach((b) => b.addEventListener("click", abrirGuia));
  $("guia-volver").addEventListener("click", () => { paso -= 1; pintarGuia(); });
  $("ficha").addEventListener("close", alCerrarFicha);
  window.addEventListener("popstate", seguirRuta);
  window.addEventListener("hashchange", guiaDesdeLink);
  $("vaciar").addEventListener("click", () => {
    pedido.items = {};
    guardarPedido();
    refrescar();
  });
}

function pintarSets() {
  $("escalas").replaceChildren(...escalas().map((s) => {
    const li = el("li");
    li.append(el("span", "", `${s.desde} decants`), el("b", "", `${s.descuento}% off`));
    return li;
  }));
  const partes = escalas().map((s) => `desde ${s.desde} decants tenés ${s.descuento}% off`);
  $("faq-sets").textContent = `Llevando ${partes.join(", y ")}. Podés combinar perfumes y tamaños. El descuento es sobre los decants, no sobre las botellas.`;
}

// La llama scripts/pdf.py: deja todo desplegado para imprimir el catálogo.
window.prepararPDF = () => {
  estado.pdf = true;
  pintarDecants();
  pintarBotellas();
  document.querySelectorAll("details").forEach((d) => { d.open = true; });
};

async function iniciar() {
  const [c, d] = await Promise.all([
    fetch("/config.json").then((r) => r.json()),
    fetch("/data/catalogo.json", { cache: "no-cache" }).then((r) => r.json()),
  ]);
  config = c;
  datos = d;
  $("fecha").textContent = d.actualizado;
  $("wa-general").href = linkWhatsApp($("wa-general").dataset.mensaje || "Hola! Quiero hacer una consulta.");
  cargarProductos();
  leerPedido();
  conectar();
  armarOpciones("op-entrega", "entrega", ENTREGAS);
  armarOpciones("op-pago", "pago", PAGOS);
  if (RUTA_MARCA) activarMarca();
  else {
    conectarCatalogo();
    pintarSets();
    pintarDecants();
    pintarBotellas();
  }
  refrescar();
  // Si se llega desde otra página a una sección, se acomoda ahora que el catálogo ya está armado
  if (/^#(decants|botellas|preguntas)$/.test(location.hash)) $(location.hash.slice(1))?.scrollIntoView({ behavior: "instant" });
  seguirRuta();
  guiaDesdeLink();
  document.body.dataset.listo = "1"; // señal para generar el PDF
}

iniciar();
