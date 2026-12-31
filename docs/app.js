mapboxgl.accessToken = 'pk.eyJ1Ijoic3RpbGVzIiwiYSI6ImNsd3Rpc3V2aTAzeXUydm9sMHdoN210b2oifQ.66AJmPYxe2ixku1o7Rwdlg';

const TREE_SOURCE = 'jacarandas';
const TREE_SOURCE_LAYER = 'jacaranda_tree_locations_v5';
const TREE_LAYERS = ['trees-dots', 'trees-canopy'];
// Jacaranda purple from hues.la
const VIOLET = '#7868be';

// Search area for addresses: west, south, east, north
const LA_BOUNDS = [-118.9448, 33.3328, -117.6462, 34.8233];
const MILE = 1609.34;

// Below this zoom a tap covers too many trees to pick one, so it zooms in instead
const MIN_PICK_ZOOM = 13;
const TAP_RADIUS = 22;

const $ = id => document.getElementById(id);
const wide = window.matchMedia('(min-width: 800px), (min-width: 560px) and (max-height: 480px)');
const number = n => n.toLocaleString('en-US');

function el(tag, props = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(props)) {
        if (key in node) node[key] = value;
        else node.setAttribute(key, value);
    }
    node.append(...children);
    return node;
}

/* Season */

const today = new Date();
const inBloom = today.getMonth() === 4 || today.getMonth() === 5;
if (inBloom) $('headline').textContent = 'LA’s jacarandas are blooming';
const seasonNote = inBloom ? 'Peak bloom runs through June' : 'Peak bloom: May and June';

/* Data */

const placesReady = fetch('data/places.json').then(response => {
    if (!response.ok) throw new Error(`places.json: ${response.status}`);
    return response.json();
});

let treePointsReady;

// Loads every tree location the first time a distance is needed
function loadTreePoints() {
    treePointsReady ??= Promise.all([
        placesReady,
        fetch('data/trees.bin').then(response => {
            if (!response.ok) throw new Error(`trees.bin: ${response.status}`);
            return response.arrayBuffer();
        })
    ]).then(([{ bounds: [west, south, east, north] }, buffer]) => {
        const view = new DataView(buffer);
        const points = new Float64Array(buffer.byteLength / 2);
        for (let i = 0; i < points.length; i += 2) {
            points[i] = west + view.getUint16(i * 2, true) / 65535 * (east - west);
            points[i + 1] = south + view.getUint16(i * 2 + 2, true) / 65535 * (north - south);
        }
        return points;
    }).catch(error => {
        treePointsReady = undefined;
        throw error;
    });
    return treePointsReady;
}

// Offset in meters between two nearby points
function metersBetween([lon1, lat1], [lon2, lat2]) {
    const x = (lon2 - lon1) * 111320 * Math.cos((lat1 + lat2) / 2 * Math.PI / 180);
    const y = (lat2 - lat1) * 110574;
    return Math.hypot(x, y);
}

async function treesAround(point) {
    const points = await loadTreePoints();
    let nearest = null;
    let distance = Infinity;
    let withinHalfMile = 0;
    for (let i = 0; i < points.length; i += 2) {
        const d = metersBetween(point, [points[i], points[i + 1]]);
        if (d <= MILE / 2) withinHalfMile++;
        if (d < distance) {
            distance = d;
            nearest = [points[i], points[i + 1]];
        }
    }
    return { nearest, distance, withinHalfMile };
}

function describeDistance(meters) {
    const miles = meters / MILE;
    if (miles < 0.1) return `${Math.max(50, Math.round(meters * 3.281 / 50) * 50)} feet`;
    if (miles < 10) return `${miles.toFixed(1)} miles`;
    return `${Math.round(miles)} miles`;
}

/* Map */

const map = new mapboxgl.Map({
    container: 'map',
    style: 'data/basemap.json',
    center: [-118.3157, 34.0744],
    zoom: wide.matches ? 11 : 10,
    minZoom: 7.5,
    maxZoom: 19.5,
    maxBounds: [[-120.4, 32.6], [-116.2, 35.7]],
    hash: 'map',
    dragRotate: false,
    pitchWithRotate: false,
    touchPitch: false,
    attributionControl: false
});
map.touchZoomRotate.disableRotation();
map.keyboard.disableRotation();
map.addControl(new mapboxgl.AttributionControl({ compact: true }), 'bottom-right');
if (window.matchMedia('(pointer: fine)').matches) {
    map.addControl(new mapboxgl.NavigationControl({ showCompass: false }), 'top-right');
}

// Draws a tree seen from above: overlapping clumps, lighter toward the top left
function canopyImage() {
    const size = 96;
    const canvas = el('canvas', { width: size, height: size });
    const ctx = canvas.getContext('2d');
    const clumps = [
        [48, 25, 19], [68, 36, 18], [71, 58, 18], [55, 71, 19], [33, 68, 18], [24, 48, 18], [32, 31, 17], [48, 48, 24]
    ];
    const paint = (color, dx, dy, scale) => {
        ctx.fillStyle = color;
        for (const [x, y, r] of clumps) {
            ctx.beginPath();
            ctx.arc(x + dx, y + dy, r * scale, 0, Math.PI * 2);
            ctx.fill();
        }
    };
    paint('#ffffff', 0, 0, 1.14);
    paint('#6354a6', 0, 0, 1);
    paint(VIOLET, -1, -2, .86);
    paint('#9a8dd3', -4, -6, .36);
    return ctx.getImageData(0, 0, size, size);
}

map.on('style.load', () => {
    map.addSource(TREE_SOURCE, { type: 'vector', url: 'mapbox://stiles.jacaranda_tree_locations_v5' });
    map.addSource('selected', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
    map.addImage('canopy', canopyImage(), { pixelRatio: 2 });

    // Trees sit below every label so street and place names stay readable
    const firstLabel = map.getStyle().layers.find(layer => layer.type === 'symbol')?.id;
    const trees = { source: TREE_SOURCE, 'source-layer': TREE_SOURCE_LAYER };

    map.addLayer({
        id: 'trees-glow',
        type: 'heatmap',
        ...trees,
        maxzoom: 13,
        paint: {
            'heatmap-radius': ['interpolate', ['linear'], ['zoom'], 8, 4, 10, 7, 13, 18],
            'heatmap-intensity': ['interpolate', ['linear'], ['zoom'], 8, .08, 10, .12, 13, .25],
            'heatmap-opacity': ['interpolate', ['linear'], ['zoom'], 10, .55, 12.5, 0],
            'heatmap-color': [
                'interpolate', ['linear'], ['heatmap-density'],
                0, 'rgba(120,104,190,0)',
                .2, 'rgba(120,104,190,.2)',
                .6, 'rgba(120,104,190,.45)',
                1, 'rgba(120,104,190,.75)'
            ]
        }
    }, firstLabel);

    map.addLayer({
        id: 'trees-dots',
        type: 'circle',
        ...trees,
        maxzoom: 16.5,
        paint: {
            'circle-color': VIOLET,
            'circle-radius': ['interpolate', ['linear'], ['zoom'], 8, .8, 10, 1.3, 12, 2.3, 14, 4.2, 16, 6.5],
            'circle-opacity': ['interpolate', ['linear'], ['zoom'], 10, .85, 13, 1, 15.7, 1, 16.3, 0],
            'circle-stroke-color': '#fff',
            'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 13, 0, 14, .75],
            'circle-stroke-opacity': ['interpolate', ['linear'], ['zoom'], 15.7, 1, 16.3, 0]
        }
    }, firstLabel);

    // Sized to a canopy about 30 feet wide on the ground
    map.addLayer({
        id: 'trees-canopy',
        type: 'symbol',
        ...trees,
        minzoom: 15.6,
        layout: {
            'icon-image': 'canopy',
            'icon-size': ['interpolate', ['exponential', 2], ['zoom'], 15.6, .36, 16.5, .4, 18, .92, 19.5, 2.4],
            'icon-allow-overlap': true,
            'icon-ignore-placement': true
        },
        paint: {
            'icon-opacity': ['interpolate', ['linear'], ['zoom'], 15.6, 0, 16.2, 1]
        }
    }, firstLabel);

    map.addLayer({
        id: 'selected-ring',
        type: 'circle',
        source: 'selected',
        paint: {
            'circle-color': 'rgba(0,0,0,0)',
            'circle-radius': ['interpolate', ['exponential', 2], ['zoom'], 13, 10, 16.5, 14, 18, 27, 19.5, 64],
            'circle-stroke-color': '#211c27',
            'circle-stroke-width': 3
        }
    }, firstLabel);

    const shared = new URLSearchParams(location.hash.slice(1)).get('tree')?.split(',').map(Number);
    if (shared?.length === 2 && shared.every(Number.isFinite)) selectTree(shared, { fly: true });
});

/* Sheet */

const root = document.documentElement;
const sheet = $('sheet');
const sheetHead = $('sheet-head');
const sheetBody = $('sheet-body');
let sheetState = 'peek';
let isHome = true;

function sheetHeights() {
    const full = window.innerHeight - $('top').getBoundingClientRect().bottom - 12;
    const head = sheetHead.offsetHeight;
    if (!isHome) return { fit: Math.min(full, head + sheetBody.firstElementChild.offsetHeight + bottomPadding()) };
    return { peek: head + safeBottom(), half: Math.min(full, Math.round(window.innerHeight * .5)), full };
}

const bottomPadding = () => parseFloat(getComputedStyle(sheetBody).paddingBottom);
// The body's bottom padding is at least 16px, so anything beyond that is the safe area
const safeBottom = () => Math.max(0, bottomPadding() - 16);

function layoutSheet() {
    if (wide.matches) {
        root.style.removeProperty('--sheet');
        root.classList.remove('sheet-full');
        sheetBody.inert = false;
        return;
    }
    const heights = sheetHeights();
    if (!(sheetState in heights)) sheetState = isHome ? 'peek' : 'fit';
    root.style.setProperty('--sheet', `${heights[sheetState]}px`);
    root.classList.toggle('sheet-full', sheetState === 'full');
    const collapsed = sheetState === 'peek';
    $('handle').setAttribute('aria-expanded', String(!collapsed));
    $('handle').setAttribute('aria-label', collapsed ? 'Show list of places' : 'Hide list of places');
    // The close button does this job in detail views
    $('handle').tabIndex = isHome ? 0 : -1;
    $('handle').ariaHidden = String(!isHome);
    $('browse').textContent = collapsed ? 'Browse places' : 'Show map';
    // Keeps the hidden list out of the tab order while collapsed
    sheetBody.inert = collapsed;
}

function setSheet(state) {
    sheetState = state;
    layoutSheet();
}

function toggleSheet() {
    if (!isHome) return goHome();
    setSheet(sheetState === 'peek' ? 'half' : 'peek');
}

let drag = null;
sheetHead.addEventListener('pointerdown', event => {
    const control = event.target.closest('button');
    if (wide.matches || event.button !== 0 || (control && control.id !== 'handle')) return;
    drag = { y: event.clientY, height: sheet.offsetHeight, moved: false, speed: 0, lastY: event.clientY, lastTime: event.timeStamp };
    sheetHead.setPointerCapture(event.pointerId);
});
sheetHead.addEventListener('pointermove', event => {
    if (!drag) return;
    const dy = event.clientY - drag.y;
    if (!drag.moved && Math.abs(dy) < 5) return;
    drag.moved = true;
    drag.speed = (event.clientY - drag.lastY) / Math.max(1, event.timeStamp - drag.lastTime);
    drag.lastY = event.clientY;
    drag.lastTime = event.timeStamp;
    root.classList.add('dragging');
    sheet.classList.add('dragging');
    const { peek = 60, full, fit } = sheetHeights();
    const height = Math.max(peek, Math.min(full ?? fit, drag.height - dy));
    root.style.setProperty('--sheet', `${height}px`);
});
sheetHead.addEventListener('lostpointercapture', event => {
    if (!drag) return;
    const { y, height, moved, speed, lastY, lastTime } = drag;
    drag = null;
    root.classList.remove('dragging');
    sheet.classList.remove('dragging');
    if (!moved) return toggleSheet();

    const dy = lastY - y;
    const flick = event.timeStamp - lastTime < 80 ? speed * 180 : 0;
    if (!isHome) return dy > 50 ? goHome() : layoutSheet();
    // A quick flick counts as a longer drag
    const target = height - dy - flick;
    const [state] = Object.entries(sheetHeights())
        .sort((a, b) => Math.abs(a[1] - target) - Math.abs(b[1] - target))[0];
    setSheet(state);
});
// Pointer taps are handled above. This covers the keyboard and screen readers.
$('handle').addEventListener('click', event => {
    if (event.detail === 0) toggleSheet();
});
$('browse').addEventListener('click', toggleSheet);
sheet.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !isHome) goHome();
});

// Pixel offset that centers a point in the part of the map not covered by the sheet
function visibleOffset() {
    if (wide.matches) return [0, 0];
    const top = $('top').getBoundingClientRect().bottom;
    const bottom = parseFloat(root.style.getPropertyValue('--sheet')) || 0;
    return [0, (top - bottom) / 2];
}

function visiblePadding() {
    if (wide.matches) return 50;
    const bottom = parseFloat(root.style.getPropertyValue('--sheet')) || 0;
    return { top: $('top').getBoundingClientRect().bottom + 24, bottom: bottom + 24, left: 24, right: 24 };
}

function showDetail(title, subtitle, content) {
    isHome = false;
    $('sheet-heading').textContent = title;
    $('sheet-sub').textContent = subtitle;
    $('sheet-close').hidden = false;
    $('browse').hidden = true;
    sheetBody.replaceChildren(content);
    sheetBody.scrollTop = 0;
    setSheet('fit');
    $('status').textContent = [title, subtitle].join('. ');
}

function goHome({ focus = sheet.contains(document.activeElement) } = {}) {
    isHome = true;
    clearSelection();
    $('sheet-heading').textContent = '61,000 jacarandas';
    $('sheet-sub').textContent = seasonNote;
    $('sheet-close').hidden = true;
    $('browse').hidden = false;
    placesReady.then(({ places }) => {
        if (!isHome) return;
        sheetBody.replaceChildren(el('ol', { className: 'places' }, ...places.map(place =>
            el('li', {}, el('button', { type: 'button', onclick: () => { clearSearch(); showPlace(place); } },
                el('span', {}, el('strong', {}, place.name), el('small', {}, place.region)),
                el('span', { className: 'count' }, number(place.count))
            ))
        )));
    }).catch(error => {
        console.error('Error loading places:', error);
        sheetBody.replaceChildren(el('p', {}, 'The list of places didn’t load. Reload the page to try again.'));
    });
    clearSearch();
    marker?.remove();
    setSheet('peek');
    if (focus) $('sheet-heading').focus();
}
$('sheet-close').addEventListener('click', () => goHome({ focus: true }));

// Points people to the About panel where counts may reflect missing records
function incompleteNote() {
    return el('p', { className: 'note' }, 'Records may be incomplete here. ',
        el('button', { type: 'button', className: 'text-button', onclick: () => $('about').showModal() }, 'About the data'));
}

/* Places */

// Los Angeles neighborhoods are left out because the city's inventory is in the data
const LOW_COUNT = 50;
const mayBeIncomplete = place => place.count < LOW_COUNT && place.kind !== 'Los Angeles neighborhood';

async function showPlace(place) {
    const { places } = await placesReady;
    clearSelection();
    marker?.remove();
    const sparse = mayBeIncomplete(place);
    const rank = places.filter(other => other.count > place.count).length + 1;
    const trees = place.count === 1 ? '1 jacaranda' : `${number(place.count)} jacarandas`;
    showDetail(place.name, trees, el('div', { className: 'detail' },
        el('p', {}, `${place.kind} in the ${place.region} region.${sparse ? '' : ` It ranks No. ${rank} of ${places.length} places for mapped jacarandas.`}`),
        ...(sparse ? [incompleteNote()] : [])
    ));
    // A few trees near the edge don't show where the place is, so center on the place itself
    if (sparse && place.center) {
        map.flyTo({ center: place.center, zoom: 13, offset: visibleOffset(), maxDuration: 3000 });
        return;
    }
    const [west, south, east, north] = place.bounds;
    map.fitBounds([[west, south], [east, north]], { padding: visiblePadding(), maxZoom: 15.5 });
}

/* Trees */

let selectedTree = null;
let selectionId = 0;
let marker = null;

function setHashParam(name, value) {
    const params = location.hash.slice(1).split('&').filter(part => part && !part.startsWith(`${name}=`));
    if (value) params.push(`${name}=${value}`);
    history.replaceState(history.state, '', params.length ? `#${params.join('&')}` : location.pathname + location.search);
}

function clearSelection() {
    selectionId++;
    if (!selectedTree) return;
    selectedTree = null;
    map.getSource('selected')?.setData({ type: 'FeatureCollection', features: [] });
    setHashParam('tree', null);
}

// Finds the closest mapped tree in the loaded tiles, within a few meters
function treeFeatureAt(point) {
    let best = null;
    let distance = 8;
    for (const feature of map.querySourceFeatures(TREE_SOURCE, { sourceLayer: TREE_SOURCE_LAYER })) {
        const d = metersBetween(point, feature.geometry.coordinates);
        if (d < distance) {
            distance = d;
            best = feature;
        }
    }
    return best;
}

const STREET_CLASSES = new Set(['street', 'street_limited', 'primary', 'secondary', 'tertiary', 'trunk', 'pedestrian']);

// Finds the closest named street in the basemap tiles, within 50 meters
function streetNear(point) {
    const kx = 111320 * Math.cos(point[1] * Math.PI / 180);
    const ky = 110574;
    let name = null;
    let best = 50;
    for (const { properties, geometry } of map.querySourceFeatures('composite', { sourceLayer: 'road' })) {
        if (!properties.name || !STREET_CLASSES.has(properties.class)) continue;
        const lines = geometry.type === 'LineString' ? [geometry.coordinates]
            : geometry.type === 'MultiLineString' ? geometry.coordinates : [];
        for (const line of lines) {
            for (let i = 1; i < line.length; i++) {
                const ax = (line[i - 1][0] - point[0]) * kx;
                const ay = (line[i - 1][1] - point[1]) * ky;
                const dx = (line[i][0] - point[0]) * kx - ax;
                const dy = (line[i][1] - point[1]) * ky - ay;
                const t = Math.max(0, Math.min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy || 1)));
                const d = Math.hypot(ax + t * dx, ay + t * dy);
                if (d < best) {
                    best = d;
                    name = properties.name;
                }
            }
        }
    }
    return name;
}

function renderTree() {
    const { point, place, street } = selectedTree;
    const [lon, lat] = point.map(v => v.toFixed(6));
    const link = (label, href, className = 'button') => el('a', { className, href, target: '_blank', rel: 'noopener' }, label);
    const share = el('button', { type: 'button', className: 'button', onclick: () => shareTree(share) }, 'Share');
    showDetail(street ? `Jacaranda near ${street}` : 'Jacaranda tree', place ?? 'Los Angeles County',
        el('div', { className: 'detail' }, el('div', { className: 'actions' },
            link('Street View', `https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=${lat},${lon}`, 'button primary'),
            link('Directions', `https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}`),
            share
        ))
    );
}

async function shareTree(button) {
    const url = location.href;
    try {
        if (navigator.share && window.matchMedia('(pointer: coarse)').matches) {
            await navigator.share({ title: 'A jacaranda in LA', url });
        } else {
            await navigator.clipboard.writeText(url);
            button.textContent = 'Link copied';
            $('status').textContent = 'Link copied';
        }
    } catch (error) {
        if (error.name !== 'AbortError') button.textContent = 'Couldn’t share';
    }
}

function selectTree(point, { feature = null, fly = false } = {}) {
    clearSelection();
    const id = selectionId;
    selectedTree = { point, place: feature?.properties.name, street: fly ? null : streetNear(point) };
    const drawRing = () => map.getSource('selected')?.setData({
        type: 'Feature', properties: {}, geometry: { type: 'Point', coordinates: selectedTree.point }
    });
    drawRing();
    setHashParam('tree', point.map(v => v.toFixed(5)).join(','));
    renderTree();

    if (fly) {
        map.flyTo({ center: point, zoom: Math.max(map.getZoom(), 17), offset: visibleOffset(), maxDuration: 3000 });
        // The place and street come from map tiles, which load after the move
        map.once('idle', () => {
            if (id !== selectionId) return;
            const found = treeFeatureAt(point);
            if (found) {
                selectedTree.point = found.geometry.coordinates;
                selectedTree.place = found.properties.name;
                drawRing();
            }
            selectedTree.street = streetNear(selectedTree.point);
            renderTree();
        });
        return;
    }

    // Move the map only if the sheet or search box covers the tree
    if (wide.matches) return;
    const { y } = map.project(point);
    const visibleTop = $('top').getBoundingClientRect().bottom + 24;
    const visibleBottom = window.innerHeight - parseFloat(root.style.getPropertyValue('--sheet')) - 40;
    if (y < visibleTop || y > visibleBottom) map.easeTo({ center: point, offset: visibleOffset() });
}

function treeNearPixel({ x, y }, radius) {
    const layers = TREE_LAYERS.filter(id => map.getLayer(id));
    if (!layers.length) return null;
    const features = map.queryRenderedFeatures([[x - radius, y - radius], [x + radius, y + radius]], { layers });
    let best = null;
    let distance = Infinity;
    for (const feature of features) {
        const p = map.project(feature.geometry.coordinates);
        const d = Math.hypot(p.x - x, p.y - y);
        if (d < distance) {
            distance = d;
            best = feature;
        }
    }
    return best;
}

map.on('click', event => {
    closeResults();
    $('search').blur();
    const feature = treeNearPixel(event.point, TAP_RADIUS);
    if (feature && map.getZoom() < MIN_PICK_ZOOM) {
        map.easeTo({ center: event.lngLat, zoom: Math.min(map.getZoom() + 2.5, 15), offset: visibleOffset() });
    } else if (feature) {
        selectTree(feature.geometry.coordinates.slice(), { feature });
    } else if (!isHome) {
        goHome();
    } else if (sheetState !== 'peek') {
        setSheet('peek');
    }
});

if (window.matchMedia('(hover: hover)').matches) {
    map.on('mousemove', event => {
        map.getCanvas().style.cursor = treeNearPixel(event.point, 8) ? 'pointer' : '';
    });
}

/* Near a point: used by address search and Near me */

async function showNearby(point, title) {
    clearSelection();
    const id = selectionId;
    marker?.remove();
    marker = new mapboxgl.Marker({ element: el('div', { className: 'you' }) }).setLngLat(point).addTo(map);

    let result;
    try {
        result = await treesAround(point);
    } catch (error) {
        console.error('Error loading tree locations:', error);
    }
    if (id !== selectionId) return;

    if (!result) {
        showDetail(title, 'Tree distances didn’t load', el('div', { className: 'detail' },
            el('p', {}, 'You can still look for purple marks on the map around this spot.')));
        map.flyTo({ center: point, zoom: 15, offset: visibleOffset(), maxDuration: 3000 });
        return;
    }

    const { nearest, distance, withinHalfMile } = result;
    const farAway = distance > 30 * MILE;
    const subtitle = withinHalfMile === 0 ? 'No mapped jacarandas within half a mile'
        : withinHalfMile === 1 ? '1 jacaranda within half a mile'
        : `${number(withinHalfMile)} jacarandas within half a mile`;
    showDetail(title, subtitle, el('div', { className: 'detail' },
        el('p', {}, `The closest one is about ${describeDistance(distance)} away.`),
        ...(withinHalfMile === 0 && !farAway ? [incompleteNote()] : []),
        el('div', { className: 'actions' },
            el('button', { type: 'button', className: 'button primary', onclick: () => selectTree(nearest, { fly: true }) }, 'Show the closest tree'))
    ));

    if (farAway) {
        // Too far away to frame both points usefully
        marker.remove();
        return;
    }
    // Frame the point and its closest tree, with the point in the middle
    const dx = Math.max(Math.abs(nearest[0] - point[0]), .003);
    const dy = Math.max(Math.abs(nearest[1] - point[1]), .003);
    map.fitBounds([[point[0] - dx, point[1] - dy], [point[0] + dx, point[1] + dy]], {
        padding: visiblePadding(), maxZoom: 16, maxDuration: 3000
    });
}

const locateButton = $('locate');
locateButton.addEventListener('click', () => {
    if (locateButton.getAttribute('aria-busy') === 'true') return;
    const failed = message => {
        locateButton.removeAttribute('aria-busy');
        clearSelection();
        showDetail('Couldn’t find your location', message, el('div', { className: 'detail' },
            el('div', { className: 'actions' },
                el('button', { type: 'button', className: 'button primary', onclick: () => $('search').focus() }, 'Search for an address'))));
    };
    if (!navigator.geolocation) return failed('This browser doesn’t share locations.');
    locateButton.setAttribute('aria-busy', 'true');
    loadTreePoints().catch(() => {});
    navigator.geolocation.getCurrentPosition(
        ({ coords }) => {
            locateButton.removeAttribute('aria-busy');
            clearSearch();
            showNearby([coords.longitude, coords.latitude], 'Near you');
        },
        error => failed(error.code === error.PERMISSION_DENIED
            ? 'Location access is off for this site.'
            : 'Your device didn’t return a location.'),
        { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 }
    );
});

/* Search */

const input = $('search');
const results = $('results');
let options = [];
let activeOption = -1;
let searchTimer;
let searchRequest;

const plain = text => text.toLowerCase().normalize('NFD').replace(/[^a-z0-9 ]/g, '');

async function matchPlaces(query) {
    const { places } = await placesReady.catch(() => ({ places: [] }));
    const q = plain(query);
    return places
        .map(place => ({ place, at: ` ${plain(place.name).replace(/-/g, ' ')}`.indexOf(` ${q}`) }))
        .filter(match => match.at >= 0)
        .sort((a, b) => a.at - b.at || b.place.count - a.place.count)
        .slice(0, 4)
        .map(({ place }) => ({
            title: place.name,
            note: `${place.region} · ${number(place.count)} jacarandas`,
            go: () => showPlace(place)
        }));
}

async function matchAddresses(query, signal) {
    const params = new URLSearchParams({
        access_token: mapboxgl.accessToken,
        bbox: LA_BOUNDS.join(','),
        proximity: '-118.2437,34.0522',
        types: 'address,postcode,poi',
        country: 'us',
        limit: '4'
    });
    const response = await fetch(`https://api.mapbox.com/geocoding/v5/mapbox.places/${encodeURIComponent(query)}.json?${params}`, { signal });
    if (!response.ok) throw new Error(`Address search: ${response.status}`);
    const { features } = await response.json();
    return features.map(feature => {
        const [title, ...rest] = feature.place_name.replace(/, United States$/, '').split(', ');
        return { title, note: rest.join(', '), go: () => showNearby(feature.center, title) };
    });
}

function closeResults() {
    clearTimeout(searchTimer);
    searchRequest?.abort();
    results.hidden = true;
    input.setAttribute('aria-expanded', 'false');
    setActive(-1);
}

function setActive(index) {
    activeOption = index;
    [...results.children].forEach((item, i) => {
        if (item.getAttribute('role') === 'option') item.setAttribute('aria-selected', String(i === index));
    });
    if (index >= 0) {
        input.setAttribute('aria-activedescendant', `result-${index}`);
        results.children[index].scrollIntoView({ block: 'nearest' });
    } else {
        input.removeAttribute('aria-activedescendant');
    }
}

function renderResults(items, message) {
    options = items;
    results.replaceChildren(...items.map((item, i) => el('li', { id: `result-${i}`, role: 'option', 'aria-selected': 'false', onclick: () => choose(i) },
        el('strong', {}, item.title), el('small', {}, item.note))));
    if (message) results.append(el('li', { className: 'empty', role: 'presentation' }, message));
    results.hidden = !items.length && !message;
    input.setAttribute('aria-expanded', String(!results.hidden));
    setActive(-1);
    if (!results.hidden) $('status').textContent = message ?? `${items.length} results`;
}

function choose(index) {
    const option = options[index];
    if (!option) return;
    input.value = option.title;
    closeResults();
    input.blur();
    option.go();
}

async function runSearch(query) {
    searchRequest?.abort();
    const request = searchRequest = new AbortController();
    const places = await matchPlaces(query);
    if (request.signal.aborted) return;
    if (query.length < 3) return renderResults(places);
    if (places.length) renderResults(places);
    try {
        const addresses = await matchAddresses(query, request.signal);
        if (request.signal.aborted) return;
        const items = [...places, ...addresses].slice(0, 6);
        renderResults(items, items.length ? undefined : 'No matches in LA County. Try a street address.');
    } catch (error) {
        if (error.name === 'AbortError') return;
        console.error(error);
        renderResults(places, 'Address search isn’t working right now.');
    }
}

input.addEventListener('input', () => {
    const query = input.value.trim();
    $('search-clear').hidden = !input.value;
    clearTimeout(searchTimer);
    if (!query) return closeResults();
    searchTimer = setTimeout(() => runSearch(query), 200);
});
input.addEventListener('focus', () => {
    if (isHome) setSheet('peek');
    input.select();
});
input.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
        closeResults();
    } else if (event.key === 'Enter') {
        choose(Math.max(0, activeOption));
    } else if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && !results.hidden && options.length) {
        event.preventDefault();
        const step = event.key === 'ArrowDown' ? 1 : -1;
        setActive((activeOption + step + options.length + (activeOption < 0 && step < 0 ? 1 : 0)) % options.length);
    }
});
function clearSearch() {
    input.value = '';
    $('search-clear').hidden = true;
    closeResults();
}

$('search-clear').addEventListener('click', () => {
    clearSearch();
    marker?.remove();
    input.focus();
});
document.addEventListener('pointerdown', event => {
    if (!event.target.closest('.search')) closeResults();
});

/* About dialog */

const about = $('about');
$('about-open').addEventListener('click', () => about.showModal());
if (!('closedBy' in HTMLDialogElement.prototype)) {
    const outside = event => {
        const box = about.getBoundingClientRect();
        return event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom;
    };
    let pressedOutside = false;
    about.addEventListener('pointerdown', event => { pressedOutside = outside(event); });
    about.addEventListener('pointerup', event => { if (pressedOutside && outside(event)) about.close(); });
}

/* Start */

window.addEventListener('resize', layoutSheet);
wide.addEventListener('change', layoutSheet);
document.fonts.ready.then(layoutSheet);
goHome({ focus: false });
