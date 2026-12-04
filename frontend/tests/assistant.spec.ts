
import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';

const pool = {
  id: 'piscina', name: 'Piscina Municipal', short_name: 'Piscina Municipal',
  address: 'Ricardo Grellet de los Reyes 2101, Peñalolén',
  latitude: -33.47812, longitude: -70.54212, style: 'pool',
  services: ['Cursos y talleres de piscina'],
  service_questions: [{
    label: 'Cursos y talleres de piscina',
    question: '¿Dónde puedo ver los cursos y talleres que se imparten en la Piscina Temperada de Peñalolén?',
  }],
  source_url: 'https://tramites.penalolen.cl/Tramites/buscar',
  map_source: 'https://www.openstreetmap.org/way/678461082',
  service: '¿Dónde queda la Piscina Temperada Municipal de Peñalolén?',
};
const townHall = { ...pool, id: 'cav', name: 'Centro de Atención al Vecino', short_name: 'Atención al Vecino',
  latitude: -33.47678, longitude: -70.54261, style: 'civic', address: 'Av. Grecia 8735, Peñalolén', service: null };
const civilRegistry = { ...townHall, id: 'registro-civil', name: 'Registro Civil de Peñalolén', short_name: 'Registro Civil',
  latitude: -33.47669, longitude: -70.54148, access_note: 'El Centro Cívico tiene acceso peatonal por Av. Grecia.' };

test('consulta, fuente, valoración y mapa centrado en el recinto', async ({ page }) => {
  let sessionId: string;
  await page.route('**/api/chat', async (route) => {
    const request = route.request().postDataJSON();
    expect(request.message).toBe('¿Dónde queda la Piscina Municipal?');
    expect(request.session_id).toBeTruthy();
    sessionId = request.session_id;
    await route.fulfill({ json: {
      answer: 'Orientación sobre la Piscina Municipal.',
      intro: 'Aquí puedes encontrar la Piscina Municipal.',
      sections: [{ title: 'Información del trámite', lines: ['Para tu visita en www.minvu.cl, revisa la información disponible.', '1. Confirma la actividad.', '2. Revisa la dirección.'] }],
      sources: [{ id: 3, pregunta: pool.service, hoja: 'Revisdas', direccion: 'Corporación Deportes' }],
      actions: [{ label: 'Ver directorio municipal', url: pool.source_url }, { label: 'Enlace inválido', url: 'javascript:alert(1)' }],
      buildings: [pool], interaction_id: '42',
    } });
  });
  await page.route('**/api/chat/42/feedback', async (route) => {
    expect(route.request().method()).toBe('PUT');
    expect(route.request().postDataJSON()).toEqual({ helpful: true, session_id: sessionId });
    await route.fulfill({ status: 204 });
  });
  await page.route('**/api/buildings', (route) => route.fulfill({ json: [townHall, pool, civilRegistry] }));

  await page.goto('/');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Peñalolén, tu asistente virtual municipal');
  await expect(page.getByRole('banner')).toHaveCSS('background-color', 'rgb(37, 45, 107)');
  await expect(page.locator('.hero-photo')).toHaveJSProperty('complete', true);
  expect(await page.locator('.hero-photo').evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0);
  await page.getByRole('textbox', { name: 'Tu consulta municipal' }).fill('¿Dónde queda la Piscina Municipal?');
  await page.getByRole('button', { name: 'Enviar consulta' }).click();
  await expect(page.getByRole('listitem').filter({ hasText: 'Revisa la dirección.' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'www.minvu.cl' })).toHaveAttribute('href', 'https://www.minvu.cl/');
  await expect(page.getByRole('link', { name: 'Enlace inválido' })).toHaveCount(0);
  await page.getByText('Ver fuente municipal', { exact: true }).click();
  await expect(page.getByText('Base municipal · Revisdas · Ficha 3')).toBeVisible();
  await page.getByRole('button', { name: 'Sí', exact: true }).click();
  await expect(page.getByText('Gracias por tu valoración.')).toBeVisible();
  const open = page.getByRole('button', { name: 'Ver en el mapa 3D' });
  await open.click();
  const map = page.getByRole('dialog', { name: 'Mapa 3D de Peñalolén' });
  await expect(map.getByRole('button', { name: 'Piscina Municipal' })).toHaveAttribute('aria-pressed', 'true');
  await expect(map.getByRole('link', { name: 'Cómo llegar' })).toHaveAttribute('href', /destination=-33\.47812%2C-70\.54212$/);
  await expect(map.locator('canvas')).toBeVisible();
  await expect(map.locator('.geo-marker[data-selected=true]')).toHaveCount(1);
  await map.getByRole('button', { name: 'Girar a la derecha' }).click();
  await map.getByRole('button', { name: 'Acercar' }).click();
  await map.getByRole('button', { name: 'Atención al Vecino' }).click();
  await expect(map.getByRole('heading', { name: townHall.name })).toBeVisible();
  await expect(map.getByRole('link', { name: 'Cómo llegar' })).toHaveAttribute('href', /destination=-33\.47678%2C-70\.54261$/);
  await map.locator('.map-places').getByRole('button', { name: 'Registro Civil', exact: true }).click();
  await expect(map.getByText(civilRegistry.access_note)).toBeVisible();
  await expect(map.getByRole('link', { name: 'Cómo llegar' })).toHaveAttribute('href', /destination=-33\.47669%2C-70\.54148$/);
  await page.keyboard.press('Escape');
  await expect(map).toHaveCount(0);
  await expect(open).toBeFocused();
  await open.click();
  await map.getByRole('button', { name: 'Cursos y talleres de piscina' }).click();
  await expect(map).toHaveCount(0);
  const question = page.getByRole('textbox', { name: 'Tu consulta municipal' });
  await expect(question).toHaveValue(pool.service_questions[0].question);
  await expect(question).toBeFocused();
});

test('convierte las URLs del texto municipal en enlaces clickeables', async ({ page }) => {
  await page.route('**/api/chat', (route) => route.fulfill({ json: {
    answer: 'Postula en www.minvu.cl.',
    intro: 'Postula en www.minvu.cl.',
    sections: [{ title: 'Información', lines: ['También puedes revisar https://www.minvu.cl/programas.'] }],
  } }));

  await page.goto('/');
  await page.getByRole('textbox', { name: 'Tu consulta municipal' }).fill('¿Dónde postulo?');
  await page.getByRole('button', { name: 'Enviar consulta' }).click();
  await expect(page.getByRole('link', { name: 'www.minvu.cl', exact: true })).toHaveAttribute('href', 'https://www.minvu.cl/');
  await expect(page.getByRole('link', { name: 'https://www.minvu.cl/programas', exact: true }))
    .toHaveAttribute('href', 'https://www.minvu.cl/programas');
});

test('exporta el historial visible como JSON y conserva contenido adicional', async ({ page }) => {
  test.skip(process.env.VITE_ENABLE_CHAT_EXPORT !== 'true', 'Requiere habilitar la exportación en el servidor de pruebas.');
  const contact = {
    unit: 'OIRS municipal', address: townHall.address, phone: null, email: null,
    url: townHall.source_url, source_url: townHall.source_url, building: townHall.id,
  };
  const response = {
    answer: 'Orientación sobre la piscina.',
    intro: 'Aquí puedes ver cómo llegar.',
    sections: [{ title: 'Pasos', lines: ['1. Consulta los horarios.'] }],
    sources: [{ id: 3, hoja: 'Revisdas' }],
    actions: [{ label: 'Ver directorio', url: pool.source_url }],
    suggestions: [{ label: 'Ver horarios', question: '¿Cuál es el horario?' }],
    referral: { ...contact, central: contact },
    buildings: [{ ...pool, photo_url: '/recintos/piscina.jpg', photo_caption: 'Piscina Municipal' }],
    attachments: [{ kind: 'pdf', label: 'Guía de ejemplo' }],
  };
  await page.route('**/api/chat', (route) => route.request().postDataJSON().message === '¿Cuál es el horario?'
    ? route.fulfill({ status: 503 })
    : route.fulfill({ json: { ...response, interaction_id: 'demo' } }));
  await page.route('**/api/chat/demo/feedback', (route) => route.fulfill({ status: 204 }));

  await page.goto('/');
  const input = page.getByRole('textbox', { name: 'Tu consulta municipal' });
  await input.fill('¿Dónde está la piscina?');
  await input.press('Enter');
  await page.getByRole('button', { name: 'No', exact: true }).click();
  await expect(page.getByText('Gracias por tu valoración.')).toBeVisible();
  await page.getByRole('button', { name: 'Ver horarios' }).click();
  await expect(page.getByText(/No pude conectarme/)).toBeVisible();
  await input.fill('Borrador sin enviar');

  const downloadPromise = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Exportar conversación en JSON' }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toMatch(/^penalolin-.*\.json$/);
  const contents = await readFile(await download.path(), 'utf8');
  expect(JSON.parse(contents)).toEqual({
    schema_version: 1,
    assistant: 'Peñalolín',
    exported_at: expect.any(String),
    welcome: { title: expect.stringContaining('Peñalolín'), text: expect.any(String), suggestions: expect.any(Array) },
    turns: [
      { question: '¿Dónde está la piscina?', status: 'answered', response, feedback: { helpful: false } },
      {
        question: '¿Cuál es el horario?', status: 'error',
        error: { message: expect.stringContaining('No pude conectarme'), contact: { label: '+56 2 2486 8000', url: 'tel:+56224868000' } },
      },
    ],
  });
});

test('acceso móvil, movimiento reducido, error temporal y derivación', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  let attempts = 0;
  await page.route('**/api/chat', async (route) => {
    attempts++;
    if (attempts === 1) return route.fulfill({ status: 503 });
    await route.fulfill({ json: {
      answer: 'La oficina puede revisar tu caso.',
      referral: {
        unit: 'OIRS municipal', phone: '+56 2 2486 8000', address: townHall.address,
        email: 'oirsdigital@penalolen.cl', url: townHall.source_url, source_url: townHall.source_url,
      },
    } });
  });

  await page.goto('/');
  if (process.env.VITE_ENABLE_CHAT_EXPORT !== 'true') {
    await expect(page.getByRole('button', { name: 'Exportar conversación en JSON' })).toHaveCount(0);
  }
  await expect(page.locator('.avatar-orbit .message-avatar')).toHaveCSS('animation-name', 'none');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  await page.getByRole('button', { name: 'Licencia de conducir' }).click();
  await expect(page.getByText(/No pude conectarme/)).toBeVisible();
  await page.getByRole('button', { name: 'Reintentar', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Dónde pueden ayudarte' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'oirsdigital@penalolen.cl' })).toHaveAttribute('href', 'mailto:oirsdigital@penalolen.cl');
  await expect(page.getByRole('button', { name: 'Enviar consulta' })).toBeDisabled();
  expect(attempts).toBe(2);
});

test.describe('mapa en pantallas táctiles', () => {
  test.use({ hasTouch: true, isMobile: true, deviceScaleFactor: 2, reducedMotion: 'reduce' });

  test('permite explorar, abrir una ficha y volver al chat', async ({ page }) => {
    await page.route('**/api/buildings', (route) => route.fulfill({ json: [townHall, pool] }));
    await page.setViewportSize({ width: 320, height: 568 });
    await page.goto('/');
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
    await page.getByRole('button', { name: 'Mapa 3D', exact: true }).tap();
    const map = page.getByRole('dialog');
    const picker = map.getByRole('combobox', { name: 'Elegir recinto' });
    const close = map.getByRole('button', { name: 'Cerrar mapa' });
    await expect(picker).toBeInViewport();
    await expect(map.locator('canvas')).toBeVisible();
    await map.getByRole('button', { name: 'Acercar' }).tap();
    await picker.selectOption('piscina');
    await expect(map.locator('.geo-marker[data-selected=true]')).toBeVisible();

    await page.setViewportSize({ width: 812, height: 375 });
    await expect(picker).toBeInViewport();
    await map.getByRole('button', { name: 'Ver ficha' }).tap();
    const heading = map.getByRole('heading', { name: pool.name });
    await expect(heading).toBeFocused();
    await expect(heading).toBeInViewport();
    await expect(close).toBeInViewport();
    await expect(map.getByRole('link', { name: 'Cómo llegar' })).toHaveAttribute('href', /destination=-33\.47812%2C-70\.54212$/);
    await map.getByRole('button', { name: 'Cursos y talleres de piscina' }).tap();
    await expect(map).toHaveCount(0);
    await expect(page.getByRole('textbox', { name: 'Tu consulta municipal' })).toHaveValue(pool.service_questions[0].question);
  });

  test('deja consultar las fichas sin WebGL', async ({ page }) => {
    await page.addInitScript(() => {
      const getContext = HTMLCanvasElement.prototype.getContext;
      Object.defineProperty(HTMLCanvasElement.prototype, 'getContext', {
        value: function (this: HTMLCanvasElement, type: string, ...args: unknown[]) {
          return type.startsWith('webgl') ? null : Reflect.apply(getContext, this, [type, ...args]);
        },
      });
    });
    await page.setViewportSize({ width: 390, height: 844 });
    await page.route('**/api/buildings', (route) => route.fulfill({ json: [pool] }));
    await page.goto('/');
    await page.getByRole('button', { name: 'Mapa 3D', exact: true }).tap();
    const map = page.getByRole('dialog');
    await expect(map.getByText(/La vista 3D no está disponible/)).toBeVisible();
    await map.getByRole('combobox', { name: 'Elegir recinto' }).selectOption('piscina');
    await map.getByRole('button', { name: 'Ver ficha' }).tap();
    await expect(map.getByRole('link', { name: 'Cómo llegar' })).toBeVisible();
  });
});

test('el navegador consulta la API real y envía feedback', async ({ page }) => {
  test.skip(process.env.RUN_LIVE_API !== '1', 'Requiere Uvicorn en el puerto 8000');
  await page.goto('/');
  await page.getByRole('button', { name: 'Licencia de conducir' }).click();
  await expect(page.getByText(/agendar una hora a través del sitio web oficial/i)).toBeVisible();
  await page.getByRole('button', { name: 'Sí', exact: true }).click();
  await expect(page.getByText('Gracias por tu valoración.')).toBeVisible();
  await page.getByRole('button', { name: 'Ver en el mapa 3D' }).click();
  await expect(page.getByRole('dialog').getByRole('heading', { name: 'Centro de Atención al Vecino' })).toBeVisible();
});


test('saluda, aclara un tema general y responde al elegir una consulta', async ({ page }) => {
  test.skip(process.env.RUN_LIVE_API !== '1', 'Requiere Uvicorn en el puerto 8000');
  await page.goto('/');
  const input = page.getByRole('textbox', { name: 'Tu consulta municipal' });
  await input.fill('Hola');
  await input.press('Enter');
  await expect(page.locator('.assistant-turn.replied .answer-intro').last()).toContainText('Soy Peñalolín');
  await expect(page.getByRole('list', { name: 'Consultas sugeridas' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Dónde pueden ayudarte' })).toHaveCount(0);

  await input.fill('piscina');
  await input.press('Enter');
  await page.getByRole('button', { name: 'Ver horarios de la piscina' }).click();
  await expect(page.getByText(/Horario continuado/i)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Ver en el mapa 3D' })).toBeVisible();
});
