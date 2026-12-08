from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from review_app import bootstrap, existing_ledger
from review_dashboard import dashboard, change
from review_engine import apply
from .test_finance import A, B, modern
from .test_review import dated


class AnalyticsTest(unittest.TestCase):
    def test_series_tolerates_missing_month_price_change_and_quarterly_variation(self):
        from analytics import series_for, merchant
        data=[]
        for provider, days in [('Netflix',[('2025-01-02',1000),('2025-02-04',1000),('2025-04-03',1600),('2025-05-02',1600)]),
                               ('Stadtwerke',[('2025-01-04',5000),('2025-04-04',10000),('2025-07-05',6000)])]:
            for day,cents in days:
                data.append(dict(id=len(data)+1,day=day,cents=-cents,account='Girokonto 1',merchant=provider,party=provider,
                                 memo='Strom' if provider=='Stadtwerke' else 'Abo',category='',merchant_source='Normalisierte Gegenpartei',status='active',flow_kind='household'))
        series={s['merchant']:s for s in series_for(data)}
        self.assertEqual((series['Netflix']['cadence'],series['Netflix']['kind']),('Monatlich','Abo'))
        self.assertEqual(series['Stadtwerke']['cadence'],'Quartalsweise')
        self.assertEqual(merchant(dict(party='Amazon Payments Europe',memo='Bestellung'))[0],'Amazon / Amazon Payments')
        self.assertEqual(merchant(dict(party='PayPal',memo='Netflix'))[0],'Netflix')
    def test_energy_split_mandates_not_yearly_installments(self):
        from analytics import series_for
        rows=[]; refs={}
        for product,day in [('Gas',2),('Strom',12)]:
            for year in (2024,2025):
                for month in range(1,7):
                    i=len(rows)+1; refs[i]=f'Creditor / {product}Mandat / Zeitpunkt{i}'
                    rows.append(dict(id=i,day=f'{year}-{month:02}-{day:02}',cents=-(8800 if year==2024 else 9600),account='A',merchant='E.ON',party='E.ON',memo=f'Abschlag ({product}) {month}',category='Wohnen / Energie & Wasser',merchant_source='Normalisiert',status='active',flow_kind='household'))
        result=list(series_for(rows,refs))
        self.assertEqual({(s['product'].lower(),s['cadence'],len(s['ids'])) for s in result},{('gas','Monatlich',12),('strom','Monatlich',12)})
        self.assertEqual(len({i for s in result for i in s['ids']}),24)
        parking=[dict(t,merchant='Parkhaus',party='Parkhaus',memo='Parken',category='Mobilität / Fahrzeug') for t in rows[:3]]
        self.assertTrue(all(s['kind']!='Vertrag' for s in series_for(parking)))

    def test_cost_and_contract_annotations_survive_reopen_and_preserve_decisions(self):
        with TemporaryDirectory() as temp:
            root=Path(temp); path=root/'review.sqlite3'
            def monthly(month, amount, party='Anbieter', memo='Internet'):
                return dated(amount,3,party=party,memo=memo).replace('03.01.2025',f'03.{month:02}.2025')
            rent=[monthly(m,'-50' if m<4 else '-55') for m in range(1,5)]
            annual=[dated('-120',5,party='Versicherung',memo='Police').replace('2025',str(y)) for y in (2024,2025)]
            (root/'a.csv').write_bytes(modern(A,*rent,*annual,dated('-100',10,memo='ETF Sparplan'),dated('-10',11,memo='Depotgebühr'),dated('-15',12,party='PayPal',memo='Lidl Online'),dated('-25',13,party='PayPal',memo='Online Zahlung'),dated('-500',20,memo='Tagesgeld'),dated('-70',26,memo='Intern')))
            (root/'b.csv').write_bytes(modern(B,dated('70',26)))
            bootstrap(path,root)
            with closing(existing_ledger(path)) as db:
                rows=dashboard(db)['tx']; ids=lambda text:[r['id'] for r in rows if r['memo']==text]
                apply(db,dict(op='classify',ids=ids('Internet'),category='Kommunikation / Internet & Mobilfunk'))
                apply(db,dict(op='classify',ids=ids('Police'),category='Versicherungen / Beiträge'))
                apply(db,dict(op='classify',ids=ids('ETF Sparplan')+ids('Depotgebühr'),category='Finanzen / Sparen & Anlage'))
                apply(db,dict(op='external-transfer',id=ids('Tagesgeld')[0],own_account='Eigenes Tagesgeld',confirmed_own=True))
                apply(db,dict(op='manual-transfer',id=ids('Intern')[0],other=next(r['id'] for r in rows if r['cents']==7000)))
                before=dashboard(db); by_id={r['id']:r for r in before['tx']}
                self.assertEqual(by_id[ids('ETF Sparplan')[0]]['flow_kind'],'saving')
                self.assertEqual(by_id[ids('Tagesgeld')[0]]['flow_kind'],'saving')
                self.assertEqual(by_id[ids('Depotgebühr')[0]]['flow_kind'],'household')
                self.assertEqual(by_id[ids('Intern')[0]]['flow_kind'],'neutral')
                self.assertEqual(by_id[ids('Lidl Online')[0]]['merchant'],'Lidl')
                self.assertIn('tatsächlicher Händler offen',by_id[ids('Online Zahlung')[0]]['merchant_source'])
                monthly_series=next(s for s in before['series'] if s['cadence']=='Monatlich')
                annual_series=next(s for s in before['series'] if s['cadence']=='Jährlich')
                self.assertEqual((monthly_series['change'],annual_series['monthly']),(500,1000))
                self.assertNotEqual(monthly_series['status'],'Bestätigt')
                raw=db.execute('SELECT * FROM review_actions ORDER BY id').fetchall()
                change(db,dict(op='analysis-cost',ids=ids('Internet'),value='Regelmäßig variabel'))
                change(db,dict(op='analysis-contract',series=monthly_series['id'],value='Bestätigt'))
            with closing(existing_ledger(path)) as db:
                after=dashboard(db)
                self.assertEqual(db.execute('SELECT * FROM review_actions ORDER BY id').fetchall()[:-1],raw)
                self.assertEqual((after['income'],after['expenses'],after['done']),(before['income'],before['expenses'],before['done']))
                self.assertTrue(all(t['cost']=='Regelmäßig variabel' for t in after['tx'] if t['memo']=='Internet'))
                sid=monthly_series['id']
                self.assertEqual(next(s['status'] for s in after['series'] if s['id']==sid),'Bestätigt')
                change(db,dict(op='analysis-series-kind',series=sid,value='Abonnement'))
                change(db,dict(op='analysis-contract',series=sid,value='Abgelehnt'))
                from review_engine import scan
                scan(db)
                s=next(s for s in dashboard(db)['series'] if s['id']==sid)
                self.assertEqual((s['status'],s['kind']),('Abgelehnt','Abonnement'))
                change(db,dict(op='analysis-contract',series=sid,value='Bestätigt'))
                self.assertEqual(next(s['kind'] for s in dashboard(db)['series'] if s['id']==sid),'Abonnement')

    def test_series_integer_cent_and_rounding_edge_cases(self):
        from analytics import reprice, series_for
        # One-cent and non-divisible-by-12 amounts document Python's round-half-to-even
        # expectation on integer cents for `monthly = round(last * annual / 12)`.
        cases = [
            ('EinCentQuartal', [('2025-01-04', 1), ('2025-04-04', 1), ('2025-07-05', 1)], 'Quartalsweise', 4, 0, 4),
            ('HalbGeradeAb', [('2024-01-05', 30), ('2025-01-05', 30)], 'Jährlich', 1, 2, 30),     # 30/12 = 2.5 -> 2
            ('HalbGeradeAuf', [('2024-02-05', 18), ('2025-02-05', 18)], 'Jährlich', 1, 2, 18),    # 18/12 = 1.5 -> 2
            ('NeunNeunNeun', [('2025-01-04', 999), ('2025-04-04', 999), ('2025-07-05', 999)], 'Quartalsweise', 4, 333, 3996),
        ]
        rows = []
        for merchant_name, entries, _, _, _, _ in cases:
            for day, cents in entries:
                rows.append(dict(
                    id=len(rows) + 1,
                    day=day,
                    cents=-cents,
                    account='Girokonto 1',
                    merchant=merchant_name,
                    party=merchant_name,
                    memo='Vertrag',
                    category='Versicherungen / Beiträge',
                    merchant_source='Normalisierte Gegenpartei',
                    status='active',
                    flow_kind='household',
                ))
        by_merchant = {s['merchant']: s for s in series_for(rows)}
        for merchant_name, entries, cadence, annual, expected_monthly, expected_yearly in cases:
            s = by_merchant[merchant_name]
            self.assertEqual(s['cadence'], cadence)
            self.assertEqual(s['annual'], annual)
            self.assertIsInstance(s['last'], int)
            self.assertIsInstance(s['monthly'], int)
            self.assertIsInstance(s['yearly'], int)
            self.assertEqual(s['last'], entries[-1][1])
            self.assertEqual(s['monthly'], expected_monthly)
            self.assertEqual(s['yearly'], expected_yearly)

        # reprice preserves exact integer cents and signed delta when a newer booking is appended.
        quarterly = by_merchant['EinCentQuartal']
        extended = [
            dict(id=101, day='2025-01-04', cents=-1),
            dict(id=102, day='2025-04-04', cents=-1),
            dict(id=103, day='2025-07-05', cents=-1),
            dict(id=104, day='2025-10-05', cents=-2),
        ]
        repriced = reprice(quarterly, extended)
        self.assertEqual((repriced['last'], repriced['yearly'], repriced['monthly'], repriced['change']), (2, 8, 1, 1))

    def test_cent_totals_stay_exact_across_category_flow_and_cost_changes(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / 'review.sqlite3'
            # Classic binary-float traps (0.01, 0.10, 0.20, 19.99) plus income and refund across two accounts.
            (root / 'a.csv').write_bytes(modern(
                A,
                dated('100,01', 2, party='Arbeitgeber', memo='Gehalt'),
                dated('-0,01', 3, party='Baeckerei', memo='Ein Cent'),
                dated('-0,10', 4, party='Lidl', memo='Zehn Cent'),
                dated('-0,20', 5, party='Lidl', memo='Zwanzig Cent'),
                dated('-19,99', 6, party='Versand', memo='Bestellung'),
                dated('-50,05', 8, party='Broker', memo='ETF Sparplan'),
                dated('-25,00', 10, party='Eigenes Konto', memo='Umbuchung Extern'),
            ))
            (root / 'b.csv').write_bytes(modern(
                B,
                dated('0,09', 12, party='Zinsgutschrift', memo='Zinsen'),
                dated('-0,03', 13, party='Apotheke', memo='Drei Cent'),
            ))
            bootstrap(path, root)
            with closing(existing_ledger(path)) as db:
                initial = dashboard(db)
                by_memo = {r['memo']: r['id'] for r in initial['tx']}
                # Exact integer-cent totals before any classification changes.
                self.assertEqual(sum(r['analysis_amounts'][0] for r in initial['tx']), 10010)
                self.assertEqual(sum(r['analysis_amounts'][1] for r in initial['tx']), 9538)
                self.assertEqual(sum(r['analysis_amounts'][2] for r in initial['tx']), 0)
                self.assertEqual(sum(r['analysis_amounts'][3] for r in initial['tx']), 472)

                # Classify household expenses and savings expense; verify exact cent conservation.
                apply(db, dict(op='classify', ids=[by_memo['Ein Cent'], by_memo['Zehn Cent'], by_memo['Zwanzig Cent']], category='Alltag / Lebensmittel'))
                apply(db, dict(op='classify', ids=[by_memo['Bestellung']], category='Alltag / Shopping'))
                apply(db, dict(op='classify', ids=[by_memo['Drei Cent']], category='Gesundheit / Apotheke & Behandlung'))
                apply(db, dict(op='classify', ids=[by_memo['ETF Sparplan']], category='Finanzen / Sparen & Anlage'))
                after_saving = dashboard(db)
                self.assertEqual(sum(r['analysis_amounts'][0] for r in after_saving['tx']), 10010)
                self.assertEqual(sum(r['analysis_amounts'][1] for r in after_saving['tx']), 4533)
                self.assertEqual(sum(r['analysis_amounts'][2] for r in after_saving['tx']), 5005)
                self.assertEqual(sum(r['analysis_amounts'][3] for r in after_saving['tx']), 472)

                # Reclassify external transfer to own account: drops from household expense without losing net cashflow.
                apply(db, dict(op='external-transfer', id=by_memo['Umbuchung Extern'], own_account='Girokonto Extern', confirmed_own=True))
                after_own = dashboard(db)
                self.assertEqual(sum(r['analysis_amounts'][1] for r in after_own['tx']), 2033)
                self.assertEqual(sum(r['analysis_amounts'][2] for r in after_own['tx']), 5005)
                self.assertEqual(sum(r['analysis_amounts'][3] for r in after_own['tx']), 472)

                # Reclassifying a cost bucket moves exact integer cents between buckets while preserving total expense.
                cost_totals_before = {
                    k: sum(r['analysis_amounts'][1] for r in after_own['tx'] if r['cost'] == k)
                    for k in after_own['costs']
                }
                self.assertEqual(sum(cost_totals_before.values()), 2033)
                self.assertEqual(cost_totals_before['Regelmäßig variabel'], 34)  # 1 + 10 + 20 + 3 cents
                self.assertEqual(cost_totals_before['Unregelmäßig'], 1999)

                change(db, dict(op='analysis-cost', ids=[by_memo['Bestellung']], value='Fixkosten'))
                after_cost = dashboard(db)
                cost_totals_after = {
                    k: sum(r['analysis_amounts'][1] for r in after_cost['tx'] if r['cost'] == k)
                    for k in after_cost['costs']
                }
                self.assertEqual(sum(cost_totals_after.values()), 2033)
                self.assertEqual(cost_totals_after['Fixkosten'], 1999)
                self.assertEqual(cost_totals_after['Regelmäßig variabel'], 34)
                self.assertEqual(cost_totals_after['Unregelmäßig'], 0)
