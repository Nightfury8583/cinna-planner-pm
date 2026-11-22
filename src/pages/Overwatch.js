import React, {useMemo, useState} from 'react'
import {Heroes, SLOT_COUNT, damageCells, slotValue, ultimateValue, maxValue} from '../data/overwatch'

// Every hero is two table rows that always move together: a label row (what each number is)
// and a value row. The columns are generic; the label row says what each one means for that hero.
const COLUMNS = [
    {key: 'name', label: 'Hero'},
    {key: 'slot0', label: 'Primary Fire'},
    {key: 'slot1', label: 'Secondary Fire'},
    ...Array.from({length: SLOT_COUNT - 2}, (_, i) => ({key: `slot${i + 2}`, label: 'Other'})),
    {key: 'ultimate', label: 'Ultimate'},
    {key: 'max', label: 'Max DPS'},
]
const ROLES = ['All', 'Tank', 'Damage', 'Support']
const ROLE_ORDER = {Tank: 0, Damage: 1, Support: 2}

const fmt = (n) => (n == null ? '' : Number.isInteger(n) ? String(n) : n.toFixed(1).replace(/\.0$/, ''))

function sortValue(hero, key) {
    if (key === 'ultimate') return ultimateValue(hero)
    if (key === 'max') return maxValue(hero)
    if (key.startsWith('slot')) return slotValue(hero, Number(key.slice(4)))
    return null
}

function sortHeroes(heroes, key, dir) {
    const list = [...heroes]
    if (key === 'default') {
        return list.sort((a, b) => ROLE_ORDER[a.role] - ROLE_ORDER[b.role] || a.name.localeCompare(b.name))
    }
    if (key === 'name') {
        return list.sort((a, b) => dir * a.name.localeCompare(b.name))
    }
    return list.sort((a, b) => {
        const x = sortValue(a, key)
        const y = sortValue(b, key)
        // Blank cells always go to the bottom, whichever way the column is sorted.
        if (x == null && y == null) return a.name.localeCompare(b.name)
        if (x == null) return 1
        if (y == null) return -1
        return dir * (x - y) || a.name.localeCompare(b.name)
    })
}

function SlotLabel({cell}) {
    return <td className={`owLabel${cell && cell.ability ? ' owAbilLabel' : ''}`}>{cell ? cell.label : ''}</td>
}

function SlotValue({cell}) {
    if (!cell) return <td className="owValue owBlank"/>
    // Damaging cooldown abilities: the wiki's total when it gives one, else the biggest single hit. Never in Max DPS.
    if (cell.ability) return <td className="owValue owAbilValue" title={cell.detail}>{cell.text}</td>
    const tip = [cell.detail || cell.hit, cell.estimated ? 'estimated, not a wiki figure' : null, cell.perk ? 'needs a perk' : null]
        .filter(Boolean).join(' · ')
    if (cell.dps == null) {
        return <td className="owValue owNoDps" title={tip}>{cell.hit}</td>
    }
    return (
        <td className={`owValue${cell.perk ? ' owPerk' : ''}`} title={tip}>
            {cell.estimated ? '~' : ''}{fmt(cell.dps)}<span className="owUnit">/s</span>
            {cell.enhanced.map((e) => (
                <span className="owEnhanced" key={e.label}> ({fmt(e.dps)} {e.label})</span>
            ))}
        </td>
    )
}

// Supports get a second pair of rows (labels, then values) in green for their healing.
function HealRows({heals}) {
    const slots = Array.from({length: SLOT_COUNT}, (_, i) => heals.slots[i] || null)
    const ult = heals.ultimate
    const label = (cell) => <td className="owLabel owHealLabel">{cell ? cell.label : ''}</td>
    const value = (cell) => (
        <td className={`owValue owHealValue${cell ? '' : ' owBlank'}`} title={cell ? cell.detail : ''}>{cell ? cell.text : ''}</td>
    )
    return (
        <>
            <tr className="owLabelRow owHealRow">
                {slots.map((cell, i) => React.cloneElement(label(cell), {key: i}))}
                {label(ult)}
                <td className="owLabel owHealLabel">{heals.max ? 'Max healing' : ''}</td>
            </tr>
            <tr className="owValueRow">
                {slots.map((cell, i) => React.cloneElement(value(cell), {key: i}))}
                {value(ult)}
                <td className={`owValue owHealValue owHealMax${heals.max ? '' : ' owBlank'}`} title={heals.max ? heals.max.detail : ''}>
                    {heals.max ? <>{fmt(heals.max.value)}<span className="owUnit">/s</span></> : ''}
                </td>
            </tr>
        </>
    )
}

function HeroRows({hero}) {
    const cells = damageCells(hero)
    const slots = Array.from({length: SLOT_COUNT}, (_, i) => cells[i] || null)
    const ult = hero.ultimate
    const max = hero.maxDps
    return (
        <tbody className={`owHero owRole${hero.role}`}>
            <tr className="owLabelRow">
                <th rowSpan={hero.heals ? 4 : 2} className="owName" scope="row">
                    {hero.name}
                    <span className="owRoleTag">{hero.role}</span>
                </th>
                {slots.map((cell, i) => <SlotLabel key={i} cell={cell}/>)}
                <td className="owLabel">{ult ? ult.label : ''}</td>
                <td className="owLabel">{max ? max.label : ''}</td>
            </tr>
            <tr className="owValueRow">
                {slots.map((cell, i) => <SlotValue key={i} cell={cell}/>)}
                <td className={`owValue${ult ? '' : ' owBlank'}`} title={ult ? ult.detail : ''}>{ult ? ult.text : ''}</td>
                <td className={`owValue owMax${max ? '' : ' owBlank'}`}
                    title={max ? [max.note, max.withPerk ? `${fmt(max.withPerk)} with a perk` : null].filter(Boolean).join(' · ') : ''}>
                    {max ? fmt(max.value) : ''}{max ? <span className="owUnit">/s</span> : null}
                </td>
            </tr>
            {hero.heals ? <HealRows heals={hero.heals}/> : null}
        </tbody>
    )
}

function Overwatch() {
    const [sortKey, setSortKey] = useState('default')
    const [dir, setDir] = useState(-1) // -1 = high to low
    const [role, setRole] = useState('All')

    const rows = useMemo(
        () => sortHeroes(Heroes.filter((h) => role === 'All' || h.role === role), sortKey, dir),
        [sortKey, dir, role]
    )

    const handleSort = (key) => {
        if (key === sortKey) {
            setDir(-dir)
        } else {
            setSortKey(key)
            setDir(key === 'name' ? 1 : -1) // names start A-Z, numbers start high to low
        }
    }

    return (
        <div className="owContainer">
            <div className="owPage">
                <h1 className="owTitle">Overwatch damage</h1>
                <div className="owControls">
                    {ROLES.map((r) => (
                        <button key={r} className={`owChip${role === r ? ' owChipOn' : ''}`} onClick={() => setRole(r)}>{r}</button>
                    ))}
                    <button className="owChip" onClick={() => { setSortKey('default'); setDir(-1) }}>Reset sort</button>
                </div>
                <p className="owHint">
                    Damage per second while firing. Numbers in brackets are the boosted version (burning, infused). Orange cells are damaging abilities (biggest hit or stated total, not part of Max DPS). Green rows are healing. Max healing adds the sustained heals that can overlap and leaves out ultimates, perks and burst heals.
                    A ~ marks an estimate. Max DPS is the best sustained weapon DPS and leaves out ultimates and perks. Hover a cell for more detail.
                </p>
                <div className="owCard">
                <table className="owTable">
                    <thead>
                    <tr>
                        {COLUMNS.map((c) => (
                            <th key={c.key + c.label} className={sortKey === c.key ? 'owSorted' : ''}>
                                <button onClick={() => handleSort(c.key)}>
                                    {c.label}{sortKey === c.key ? (dir === -1 ? ' ▼' : ' ▲') : ''}
                                </button>
                            </th>
                        ))}
                    </tr>
                    </thead>
                    {rows.map((hero) => <HeroRows key={hero.id} hero={hero}/>)}
                </table>
                </div>
            </div>
        </div>
    )
}

export default Overwatch
