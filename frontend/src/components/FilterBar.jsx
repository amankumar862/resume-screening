import React from "react";

export default function FilterBar({
  search,
  onSearchChange,
  searchPlaceholder = "Search...",
  selectValue,
  onSelectChange,
  selectOptions = [],
  selectLabel = "All",
  extraControls = null,
  children = null,
}) {
  return (
    <div className="filter-bar">
      <input
        type="search"
        className="input"
        value={search}
        onChange={(e) => onSearchChange(e.target.value)}
        placeholder={searchPlaceholder}
      />
      {selectOptions.length > 0 && (
        <select
          className="select"
          value={selectValue}
          onChange={(e) => onSelectChange(e.target.value)}
        >
          <option value="">{selectLabel}</option>
          {selectOptions.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
      )}
      {extraControls}
      {children}
    </div>
  );
}
