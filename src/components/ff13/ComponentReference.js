import React, {useMemo, useState} from 'react'
import {ComponentMap, ShopMap} from '../../data/ff13'
import {boosterOptions, expOptions} from '../../utils/ff13Calc'
import {formatNumber} from './format'

// Rank 1 earns the most EXP per component. Other ranks are close to proportional, so the ranking barely changes.
const REFERENCE_RANK_INDEX = 0

const perGil = (value, price) => value / price

const formatPerGil = (n) => n.toLocaleString('en-US', {maximumFractionDigits: 2})

const BOOST_COLUMNS = [
    {key: 'name', label: 'Item'},
    {key: 'price', label: 'Price', numeric: true, render: (r) => formatNumber(r.price)},
    {key: 'bonus', label: 'Bonus', numeric: true, render: (r) => `+${formatNumber(r.bonus)}`},
    {key: 'value', label: 'Bonus / gil', numeric: true, render: (r) => formatPerGil(r.value)},
    {key: 'rank', label: 'Rank', numeric: true},
]

const EXP_COLUMNS = [
    {key: 'name', label: 'Item'},
    {key: 'price', label: 'Price', numeric: true, render: (r) => formatNumber(r.price)},
    {key: 'exp', label: 'EXP', numeric: true, render: (r) => formatNumber(r.exp)},
    {key: 'value', label: 'EXP / gil', numeric: true, render: (r) => formatPerGil(r.value)},
    {key: 'bonus', label: 'Bonus', numeric: true, render: (r) => formatNumber(r.bonus)},
    {key: 'rank', label: 'Rank', numeric: true},
]

// One tab per shop that sells at least one matching component: [{id, name, rows}]
function buildTabs(components, makeRow) {
    const allowed = new Set(components.map((c) => c.id))
    return Object.values(ShopMap)
        .map((shop) => ({
            id: shop.id,
            name: shop.name,
            rows: shop.stock
                .filter((offer) => offer.itemType === 'component' && allowed.has(offer.itemId))
                .map((offer) => makeRow(ComponentMap[offer.itemId], offer.price)),
        }))
        .filter((tab) => tab.rows.length > 0)
}

const BOOST_TABS = buildTabs(boosterOptions(Object.values(ComponentMap)), (c, price) => ({
    id: c.id,
    name: c.name,
    price,
    bonus: c.bonus,
    rank: c.rank,
    value: perGil(c.bonus, price),
}))

const EXP_TABS = buildTabs(expOptions(Object.values(ComponentMap)), (c, price) => {
    const exp = c.expByRank[REFERENCE_RANK_INDEX]
    return {id: c.id, name: c.name, price, exp, bonus: c.bonus, rank: c.rank, value: perGil(exp, price)}
})

function ReferenceTable({title, note, tabs, columns}) {
    const [tabId, setTabId] = useState(tabs[0].id)
    const [sort, setSort] = useState({key: 'value', descending: true})
    const tab = tabs.find((t) => t.id === tabId) || tabs[0]

    const rows = useMemo(() => {
        const sorted = [...tab.rows].sort((a, b) => {
            const x = a[sort.key]
            const y = b[sort.key]
            const order = typeof x === 'string' ? x.localeCompare(y) : x - y
            return (sort.descending ? -order : order) || a.name.localeCompare(b.name)
        })
        return sorted
    }, [tab, sort])

    const handleSort = (key) =>
        setSort((current) =>
            current.key === key
                ? {key, descending: !current.descending}
                : {key, descending: key !== 'name'}
        )

    return (
        <section className="ffCard">
            <h2 className="ffCardTitle">{title}</h2>
            <div className="ffTabs" role="tablist">
                {tabs.map((t) => (
                    <button
                        key={t.id}
                        type="button"
                        role="tab"
                        aria-selected={t.id === tab.id}
                        className={`ffTab${t.id === tab.id ? ' ffTabActive' : ''}`}
                        onClick={() => setTabId(t.id)}
                    >
                        {t.name}
                    </button>
                ))}
            </div>
            <div className="ffTableWrap">
                <table className="ffTable">
                    <thead>
                    <tr>
                        {columns.map((col) => (
                            <th
                                key={col.key}
                                className={col.numeric ? 'ffNum' : undefined}
                                aria-sort={sort.key === col.key ? (sort.descending ? 'descending' : 'ascending') : 'none'}
                            >
                                <button type="button" className="ffSortButton" onClick={() => handleSort(col.key)}>
                                    {col.label}{sort.key === col.key ? (sort.descending ? ' ▼' : ' ▲') : ''}
                                </button>
                            </th>
                        ))}
                    </tr>
                    </thead>
                    <tbody>
                    {rows.map((row) => (
                        <tr key={row.id}>
                            {columns.map((col) => (
                                <td key={col.key} className={col.numeric ? 'ffNum' : undefined}>
                                    {col.render ? col.render(row) : row[col.key]}
                                </td>
                            ))}
                        </tr>
                    ))}
                    </tbody>
                </table>
            </div>
            <p className="ffMuted">{note}</p>
        </section>
    )
}

function ComponentReference() {
    return (
        <>
            <ReferenceTable
                title="Boost components by shop"
                note="Organic components you can buy. Bonus is added to the item's hidden total; 501 gives 3x."
                tabs={BOOST_TABS}
                columns={BOOST_COLUMNS}
            />
            <ReferenceTable
                title="EXP components by shop"
                note="EXP shown for a rank 1 item (the most any rank gets). Other ranks scale down roughly in proportion. A negative bonus lowers the multiplier."
                tabs={EXP_TABS}
                columns={EXP_COLUMNS}
            />
        </>
    )
}

export default ComponentReference
