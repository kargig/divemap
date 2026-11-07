import { fireEvent, render, screen } from '@testing-library/react';
import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import CertificationSelector from './CertificationSelector';

describe('CertificationSelector', () => {
  const mockAvailableCerts = [
    {
      id: 15,
      name: 'Tec 50',
      slug: 'tec-50',
      organization_acronym: 'PADI',
      organization_name: 'Professional Association of Diving Instructors',
      category: 'Technical Track',
      max_depth: '50m',
    },
    {
      id: 37,
      name: 'Extended Range (XR)',
      slug: 'extended-range-xr',
      organization_acronym: 'SSI',
      organization_name: 'Scuba Schools International',
      category: 'Technical Track',
      max_depth: '45m',
    },
    {
      id: 61,
      name: 'Technical Diver 1',
      slug: 'technical-diver-1',
      organization_acronym: 'GUE',
      organization_name: 'Global Underwater Explorers',
      category: 'Technical Track',
      max_depth: '51m',
    },
    {
      id: 120,
      name: 'Deco 40',
      slug: 'deco-40',
      organization_acronym: 'RAID',
      organization_name: 'Rebreather Association of International Divers',
      category: 'Technical Track',
      max_depth: '40m',
    },
  ];

  const defaultHeaders = [
    { id: 15, name: 'Tec 50', slug: 'tec-50', organization_acronym: 'PADI' },
    { id: 37, name: 'Extended Range (XR)', slug: 'extended-range-xr', organization_acronym: 'SSI' },
  ];

  const onAddCertMock = vi.fn();
  const onRemoveCertMock = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders selected certifications and count badge', () => {
    render(
      <CertificationSelector
        availableCerts={mockAvailableCerts}
        selectedSlugs={['tec-50', 'extended-range-xr']}
        selectedHeaders={defaultHeaders}
        onAddCert={onAddCertMock}
        onRemoveCert={onRemoveCertMock}
        maxCerts={4}
      />
    );

    expect(screen.getByTestId('certification-selector')).toBeInTheDocument();
    expect(screen.getByText('2 / 4')).toBeInTheDocument();
    expect(screen.getByText('Tec 50')).toBeInTheDocument();
    expect(screen.getByText('Extended Range (XR)')).toBeInTheDocument();
  });

  it('calls onRemoveCert when remove button is clicked', () => {
    render(
      <CertificationSelector
        availableCerts={mockAvailableCerts}
        selectedSlugs={['tec-50', 'extended-range-xr']}
        selectedHeaders={defaultHeaders}
        onAddCert={onAddCertMock}
        onRemoveCert={onRemoveCertMock}
        maxCerts={4}
      />
    );

    const removeBtn = screen.getByRole('button', { name: /Remove Tec 50/i });
    fireEvent.click(removeBtn);

    expect(onRemoveCertMock).toHaveBeenCalledWith(15, 'tec-50', 'PADI');
  });

  it('allows selecting SSI Open Water when PADI Open Water is already selected without slug collision', () => {
    const certsWithSharedSlugs = [
      {
        id: 3,
        name: 'Open Water Diver (OWD)',
        slug: 'open-water-diver-owd',
        organization_acronym: 'PADI',
        organization_name: 'Professional Association of Diving Instructors',
      },
      {
        id: 28,
        name: 'Open Water Diver (OWD)',
        slug: 'open-water-diver-owd',
        organization_acronym: 'SSI',
        organization_name: 'Scuba Schools International',
      },
      {
        id: 110,
        name: 'Ocean Diver',
        slug: 'ocean-diver',
        organization_acronym: 'BSAC',
        organization_name: 'British Sub-Aqua Club',
      },
    ];

    const currentHeaders = [
      {
        id: 3,
        name: 'Open Water Diver (OWD)',
        slug: 'open-water-diver-owd',
        organization_acronym: 'PADI',
      },
      { id: 110, name: 'Ocean Diver', slug: 'ocean-diver', organization_acronym: 'BSAC' },
    ];

    render(
      <CertificationSelector
        availableCerts={certsWithSharedSlugs}
        selectedSlugs={['open-water-diver-owd', 'ocean-diver']}
        selectedHeaders={currentHeaders}
        onAddCert={onAddCertMock}
        onRemoveCert={onRemoveCertMock}
        maxCerts={4}
      />
    );

    const addBtn = screen.getByRole('button', { name: /Add Certification/i });
    fireEvent.click(addBtn);

    // Only SSI Open Water has the "Add" button since PADI is already added
    const ssiAddAction = screen.getByText('Add');
    fireEvent.click(ssiAddAction);

    // Should disambiguate with org prefix ssi:open-water-diver-owd
    expect(onAddCertMock).toHaveBeenCalledWith('ssi:open-water-diver-owd');
  });

  it('opens dropdown and allows selecting an unselected certification', () => {
    render(
      <CertificationSelector
        availableCerts={mockAvailableCerts}
        selectedSlugs={['tec-50', 'extended-range-xr']}
        selectedHeaders={defaultHeaders}
        onAddCert={onAddCertMock}
        onRemoveCert={onRemoveCertMock}
        maxCerts={4}
      />
    );

    const addBtn = screen.getByRole('button', { name: /Add Certification/i });
    fireEvent.click(addBtn);

    expect(screen.getByPlaceholderText(/Search certification/i)).toBeInTheDocument();
    expect(screen.getByText('Technical Diver 1')).toBeInTheDocument();

    const gueOption = screen.getByText('Technical Diver 1');
    fireEvent.click(gueOption);

    expect(onAddCertMock).toHaveBeenCalledWith('technical-diver-1');
  });

  it('shows maximum reached indicator when 4 certifications are selected', () => {
    const fourSlugs = ['tec-50', 'extended-range-xr', 'technical-diver-1', 'deco-40'];
    const fourHeaders = mockAvailableCerts;

    render(
      <CertificationSelector
        availableCerts={mockAvailableCerts}
        selectedSlugs={fourSlugs}
        selectedHeaders={fourHeaders}
        onAddCert={onAddCertMock}
        onRemoveCert={onRemoveCertMock}
        maxCerts={4}
      />
    );

    expect(screen.getByText('4 / 4')).toBeInTheDocument();
    expect(screen.getByText(/Maximum 4 certifications compared/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Add Certification/i })).not.toBeInTheDocument();
  });
});
