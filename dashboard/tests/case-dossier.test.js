import test from 'node:test';
import assert from 'node:assert/strict';
import { ref, computed } from 'vue';
import { useCaseDossier } from '../src/composables/useCaseDossier.js';
import { useCompanyProfile } from '../src/composables/useCompanyProfile.js';

test('useCaseDossier loads dossier, enriches metadata, tracks history and filters andamentos', async () => {
  const calls = [];
  const requestFn = async (route, params) => {
    calls.push({ route, params });
    if (route === 'dossier' && params.number === 'P1') {
      return {
        case: {
          processo: 'P1',
          classe: 'ia',
          data_autuacao: '2024-04-05',
          partes: ['Flash', 'Alelo'],
          partes_texto: 'Flash × Alelo',
          escritorios: ['BMA'],
          consultorias: ['LCA'],
          setores: ['Serviços Financeiros'],
          status: 'Em tramitação',
          indexed_documents: 42,
          etapas: [
            { ordem: 1, title: 'Autuação', date: '2024-04-05', status: 'alcancada', unit: 'PROT', docs: [] },
            { ordem: 2, title: 'Nota técnica de instauração', date: null, status: 'sem_registro', unit: null, docs: [] }
          ],
          andamentos: [
            { data: '2026-01-20T10:00:00', unidade: 'CGAA1', descricao: 'Processo recebido na unidade' },
            { data: '2024-04-05T09:00:00', unidade: 'PROT', descricao: 'Processo público gerado' }
          ]
        },
        documents: [
          { sei: '1370648', tipo: 'Representação Inicial', data: '2024-04-05', unidade: 'PROT' },
          { sei: '1691105', tipo: 'Nota Técnica 2', data: '2026-01-20', unidade: 'CGAA1' }
        ]
      };
    }
    if (route === 'dossier' && params.number === 'P2') {
      return {
        case: { processo: 'P2', classe: 'ac', rito: 'ordinario', partes: ['ABRASEL', 'Alelo'], status: 'Em tramitação' },
        documents: [{ sei: '1798412', tipo: 'Formulário', data: '2024-07-18', unidade: 'PROT' }]
      };
    }
    if (route === 'related-cases') {
      return {
        rows: [
          { processo: 'P2', classe: 'ac', rito: 'ordinario', status: 'Em tramitação', partes: ['ABRASEL', 'Alelo'] }
        ]
      };
    }
    return { rows: [] };
  };

  const dossier = useCaseDossier({
    bundle: ref({ reunioes: { documentos: [] } }),
    deeSet: computed(() => new Set()),
    requestFn
  });

  await dossier.openDossier({ processo: 'P1', tipo: 'IA', partes: 'Flash × Alelo', status: 'Em tramitação' });
  assert.equal(dossier.activeDossier.value.processo, 'P1');
  assert.equal(dossier.dossierDocs.value.length, 2);
  assert.equal(dossier.dossierTracking.value.steps.length, 2);
  assert.equal(dossier.relatedActiveCases.value.length, 1);
  assert.equal(dossier.partyActiveCaseCount('Alelo'), 1);

  dossier.dossierUnitFilter.value = 'CGAA1';
  assert.equal(dossier.filteredAndamentos.value.length, 1);
  assert.equal(dossier.filteredAndamentos.value[0].unit, 'CGAA1');

  await dossier.openRelatedCase(dossier.relatedActiveCases.value[0].row);
  assert.equal(dossier.activeDossier.value.processo, 'P2');
  assert.equal(dossier.dossierHistory.value.length, 1);
  assert.equal(dossier.dossierHistory.value[0].processo, 'P1');

  await dossier.goBackDossier();
  assert.equal(dossier.activeDossier.value.processo, 'P1');
  assert.equal(dossier.dossierHistory.value.length, 0);

  dossier.toggleDossierFullscreen();
  assert.equal(dossier.dossierFullscreen.value, true);
  dossier.closeDossier();
  assert.equal(dossier.activeDossier.value, null);
  assert.equal(dossier.dossierFullscreen.value, false);
});

test('useCompanyProfile loads company cases, filters cases and bridges to dossier', async () => {
  const closed = [];
  const navigated = [];
  const openedCases = [];
  const activeBaseTab = ref('economica');
  const baseSearch = ref('old');
  const baseHighlightFilter = ref('only');
  const modals = ref({ fullRequerentes: true });

  const requestFn = async (route, params) => {
    if (route === 'company-cases') {
      return {
        rows: [
          { processo: 'P1', classe: 'ia', status: 'Em tramitação', partes: ['Flash', 'Alelo'], consultorias: ['LCA'], escritorios: ['BMA'], duracao_dias: 100 },
          { processo: 'P2', classe: 'ac', rito: 'sumario', status: 'Julgado', partes: ['Alelo', 'VR'], consultorias: [], escritorios: ['Lefosse'], duracao_dias: 20 }
        ]
      };
    }
    return { rows: [] };
  };

  const company = useCompanyProfile({
    bundle: ref({ reunioes: { documentos: [] } }),
    deeSet: computed(() => new Set()),
    isConsultancyInHighlight: c => c.includes('LCA'),
    closeDossier: () => closed.push(true),
    openDossier: row => openedCases.push(row.processo),
    navigateToBlock: id => navigated.push(id),
    activeBaseTab,
    baseSearch,
    baseHighlightFilter,
    modals,
    requestFn
  });

  await company.openCompanyProfile('Alelo');
  assert.equal(closed.length, 1);
  assert.equal(modals.value.fullRequerentes, false);
  assert.equal(activeBaseTab.value, 'acervo');
  assert.equal(baseSearch.value, '');
  assert.equal(baseHighlightFilter.value, 'all');
  assert.deepEqual(navigated, ['bloco-7']);
  assert.equal(company.activeCompanyProfile.value.totalCases, 2);
  assert.equal(company.activeCompanyProfile.value.activeCount, 1);

  company.companyCaseFilter.value = 'active';
  assert.equal(company.filteredCompanyCases.value.length, 1);
  assert.equal(company.filteredCompanyCases.value[0].processo, 'P1');

  company.openCompanySheet();
  assert.equal(company.companyModalOpen.value, true);
  company.openCaseFromCompany(company.filteredCompanyCases.value[0]);
  assert.equal(company.companyModalOpen.value, false);
  assert.deepEqual(openedCases, ['P1']);

  company.clearCompanyFilter();
  assert.equal(company.activeCompanyName.value, null);
  assert.equal(company.activeCompanyProfile.value, null);
});
