import { useState } from 'react';
import DriverCardModal from './DriverCardModal';
import TeamCardModal from './TeamCardModal';
import ManufacturerCardModal from './ManufacturerCardModal';
import CollegeCardModal from './CollegeCardModal';

/**
 * Manages "which driver card / team card / manufacturer card popup is
 * currently open" state, and returns both the open/close handlers and a
 * ready-to-render <Modals /> element. Since driver, team, and manufacturer
 * names are clickable together on most pages now, and clicking one inside
 * an open card for another should switch which popup is showing, this
 * centralizes that so every page doesn't reimplement the same state.
 *
 * Usage:
 *   const { openDriver, openTeam, openManufacturer, Modals } = useNameCardModals();
 *   <DriverNameLink name={row.driver} onOpen={openDriver} />
 *   <TeamNameLink name={row.team} onOpen={openTeam} />
 *   <button onClick={() => openManufacturer(row.manufacturer)}>{row.manufacturer}</button>
 *   ...
 *   <Modals />
 */
export function useNameCardModals() {
  const [selectedDriver, setSelectedDriver] = useState(null);
  const [selectedTeam, setSelectedTeam] = useState(null);
  const [selectedManufacturer, setSelectedManufacturer] = useState(null);
  const [selectedCollege, setSelectedCollege] = useState(null);

  const openDriver = (name) => {
    setSelectedCollege(null);
    setSelectedTeam(null);
    setSelectedManufacturer(null);
    setSelectedDriver(name);
  };

  const openTeam = (name) => {
    setSelectedDriver(null);
    setSelectedManufacturer(null);
    setSelectedTeam(name);
  };

  const openManufacturer = (name) => {
    setSelectedDriver(null);
    setSelectedTeam(null);
    setSelectedManufacturer(name);
  };

  const openCollege = (name) => {
    setSelectedDriver(null);
    setSelectedTeam(null);
    setSelectedManufacturer(null);
    setSelectedCollege(name);
  };

  function Modals() {
    return (
      <>
        {selectedDriver && (
          <DriverCardModal
            driverName={selectedDriver}
            onClose={() => setSelectedDriver(null)}
            onOpenTeam={openTeam}
            onOpenDriver={openDriver}
            onOpenCollege={openCollege}
          />
        )}
        {selectedTeam && (
          <TeamCardModal
            teamName={selectedTeam}
            onClose={() => setSelectedTeam(null)}
            onOpenDriver={openDriver}
          />
        )}
        {selectedManufacturer && (
          <ManufacturerCardModal
            manufacturer={selectedManufacturer}
            onClose={() => setSelectedManufacturer(null)}
            onOpenDriver={openDriver}
            onOpenTeam={openTeam}
          />
        )}
        {selectedCollege && (
          <CollegeCardModal
            college={selectedCollege}
            onClose={() => setSelectedCollege(null)}
            onOpenDriver={openDriver}
          />
        )}
      </>
    );
  }

  return { openDriver, openTeam, openManufacturer, openCollege, Modals };
}
