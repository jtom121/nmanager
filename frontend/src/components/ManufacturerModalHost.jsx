import React, { useEffect } from 'react';
import { useNameCardModals } from './useNameCardModals';

/** One app-wide manufacturer pop-up that any ManufacturerNameLink without
 * its own handler opens (with its own driver/team pop-ups behind it). */
export default function ManufacturerModalHost() {
  const { openManufacturer, Modals } = useNameCardModals();
  useEffect(() => {
    const handler = (e) => openManufacturer(e.detail);
    window.addEventListener('nm-open-manufacturer', handler);
    return () => window.removeEventListener('nm-open-manufacturer', handler);
  });
  return <Modals />;
}
