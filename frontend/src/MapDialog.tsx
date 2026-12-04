
import { useEffect, useRef, useState } from 'react';
import { type Building, mapLink } from './api.ts';
import { Icon } from './Icons.tsx';
import { BuildingPhoto } from './BuildingPhoto.tsx';
import { MapViewport } from './MapViewport.tsx';

export function MapDialog({ buildings, initial, unavailable, onRetry, onClose, onService }:
  { buildings: Building[]; initial?: Building; unavailable: boolean; onRetry: () => void; onClose: () => void; onService: (query: string) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const detailHeading = useRef<HTMLHeadingElement>(null);
  const [selectedId, setSelectedId] = useState(initial?.id);
  const selected = buildings.find((building) => building.id === selectedId);
  const locationLink = selected && mapLink(selected);

  useEffect(() => {
    const node = dialog.current;
    if (node && !node.open) node.showModal();
    return () => { if (node?.open) node.close(); };
  }, []);

  return <dialog className="map-dialog" ref={dialog} onClose={() => { if (!dialog.current?.open) onClose(); }}
    aria-labelledby="map-title">
    <div className="map-heading">
      <div><h2 id="map-title">Mapa 3D de Peñalolén</h2><p>Selecciona un recinto para ver sus trámites y cómo llegar.</p></div>
      <button autoFocus className="icon-button" aria-label="Cerrar mapa" onClick={() => dialog.current?.close()}><Icon name="close"/></button>
    </div>
    <div className="map-layout">
      <div>
        {unavailable && <p role="status">El catálogo completo está temporalmente fuera de servicio. <button className="text-button" onClick={onRetry}>Reintentar</button></p>}
        {!unavailable && !buildings.length && <p role="status">Cargando recintos…</p>}
        {!!buildings.length && <div className="map-mobile-picker">
          <select aria-label="Elegir recinto" value={selectedId ?? ''}
            onChange={(event) => setSelectedId(event.target.value || undefined)}>
            <option value="" disabled>Elegir recinto</option>
            {buildings.map((building) => <option key={building.id} value={building.id}>{building.short_name}</option>)}
          </select>
          {selected && <button className="text-button" onClick={() => {
            detailHeading.current?.focus({ preventScroll: true });
            detailHeading.current?.scrollIntoView({ block: 'start' });
          }}>Ver ficha</button>}
        </div>}
        <MapViewport buildings={buildings} selected={selected} onSelect={(building) => setSelectedId(building.id)}/>
        <p className="map-credit">Modelos arquitectónicos de referencia. Calles y huellas de <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap</a>. Relieve de <a href="https://github.com/tilezen/joerd/blob/master/docs/attribution.md" target="_blank" rel="noreferrer">Mapzen Terrain Tiles</a> (USGS/NASA SRTM).</p>
        <div className="map-places" aria-label="Seleccionar recinto">
          {buildings.map((building) => <button key={building.id} aria-pressed={building.id === selectedId}
            onClick={() => setSelectedId(building.id)}><Icon name="pin" size={16}/>{building.short_name}</button>)}
        </div>
      </div>
      <aside className="map-detail" aria-live="polite">
        {selected && locationLink ? <>
          <h3 ref={detailHeading} tabIndex={-1}>{selected.name}</h3>
          <BuildingPhoto key={selected.id} building={selected}/>
          {selected.photo_caption && <p className="photo-description">{selected.photo_caption}</p>}
          <p className="location"><Icon name="pin" size={17}/>{selected.address}</p>
          {selected.access_note && <p>{selected.access_note}</p>}
          {selected.latitude == null && <p>Ubicación 3D pendiente de confirmar. Puedes consultar la dirección publicada.</p>}
          {(selected.services.length > 0 || selected.service) && <h4>Trámites y servicios</h4>}
          {selected.service && <p className="map-associated">{selected.service}</p>}
          {selected.service_questions?.length
            ? <ul>{selected.service_questions.map(({ label, question }) => <li key={label}>
              <button className="text-button" onClick={() => onService(question)}>{label} <Icon name="arrow" size={13}/></button>
            </li>)}</ul>
            : selected.services.length > 0 && <ul>{selected.services.map((service) => <li key={service}>{service}</li>)}</ul>}
          <a className="primary-button" href={locationLink.url} target="_blank" rel="noreferrer">{locationLink.label} <Icon name="external" size={16}/></a>
          <a className="source-link" href={selected.source_url} target="_blank" rel="noreferrer">Fuente municipal <Icon name="external" size={14}/></a>
        </> : <><h3>Recintos municipales</h3><p>Elige un edificio en el mapa o en la lista para abrir su ficha.</p></>}
      </aside>
    </div>
  </dialog>;
}
