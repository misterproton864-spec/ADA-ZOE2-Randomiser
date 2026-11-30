"""Seed-scoped HP monitor payload. No game executable or archive HP edits."""
import shutil
from pathlib import Path

from archive_tools import sha

HELPER='HealthMultiplierAdapter.exe'
SOURCE=Path(__file__).resolve().parent
PROTOTYPE=SOURCE/'HealthMultiplierAdapter.cs'
PINNED_EXE='b96c63f680712651d92933d896ec65aeb95788c19857dd7114526cf7ccdc3b92'


def targets(rows, hidden_aumaan=False, special_bosses=False, *, stock=None, native_story=False, native_side=False):
    result=set()
    for row in rows:
        stage=row['stage']
        for site in row['sites']:
            ids=[phase['actor_id'] for phase in site['phases']]
            if stock is not None and row.get('native_viola_preserved'):
                ids.append(site['source_actor_id'])
            for ident in ids:
                if type(ident) is not int or not 0<=ident<=0xffffffff:
                    raise ValueError('Invalid boss HP actor identity: '+stage)
                result.add((stage,ident))
    if hidden_aumaan or special_bosses:
        from hidden_boss_sources import SOURCES
        result.update((stage, actor) for _,stage,_,_,_,command,actor,_,_ in SOURCES
                      if special_bosses or command == 0xbfe5f360)
    if special_bosses:
        # Both Zakat scripts invoke the native factory that hashes "Zakat"
        # for actor registration. Its encounter script and phases stay native.
        from archive_tools import strcode32
        result.update((stage,strcode32('Zakat')) for stage in ('af02','vs_af02'))
    if stock is not None and special_bosses:
        from boss_spawn_contracts import INHERT_STORY, decode_story_boss
        from mixed_boss_catalog import payloads
        from scx_bytecode import native_calls
        for name, data in payloads(stock,'vs_fr02').items():
            if name.endswith('.scx'):
                result.update(('vs_fr02',decode_story_boss(data,offset,command)['actor_id'])
                              for offset,command in native_calls(data) if command in INHERT_STORY)
        if native_side:
            from boss_sequence_rules import FACTORIES, STAGES
            from extra_missions_rules import BOSS_STAGE

            shuffled={row['stage'] for row in rows}
            for stage in sorted(set((*STAGES,BOSS_STAGE))-shuffled):
                actors=[decode_story_boss(data,offset,command)['actor_id']
                        for name,data in payloads(stock,stage).items() if name.endswith('.scx')
                        for offset,command in native_calls(data) if command in FACTORIES]
                if len(actors)!=1:
                    raise ValueError('Expected one native boss HP target in '+stage)
                result.add((stage,actors[0]))
        if native_story:
            import mixed_boss_catalog
            from boss_test_profile import campaign_catalog
            mixed_boss_catalog.ORIGINAL=stock.path
            _,_,_,sources,*_=campaign_catalog('native-boss-health')
            result.update((stage,site['contract']['actor_id'])
                          for stage,sites in sources.items() for site in sites)
    return sorted(result)


def install(out,options,bosses,side_bosses,expected_game_exe_sha,stock):
    enemy=options['enemy_health_multiplier'];boss=options['boss_health_multiplier']
    enabled=enemy>1 or boss>1
    report=dict(enabled=enabled,enemy_multiplier=enemy,boss_multiplier=boss,
                attached_at_main_menu=enabled,gameplay_verified=False)
    if not enabled:return report
    if expected_game_exe_sha!=PINNED_EXE:
        raise ValueError('Health monitor supports only the pinned ZOE2 executable')
    hidden_aumaan=boss>1
    native_story=boss>1 and options['boss_mode']=='native'
    rows=targets(bosses+side_bosses, hidden_aumaan, special_bosses=boss>1,
                 stock=stock,native_story=native_story,native_side=True)
    if boss>1 and not rows:
        raise ValueError('Boss health multiplier has no verified combat actors in this build')
    path=Path(out)/'health-boss-targets.tsv'
    path.write_text(''.join('{}\t{}\n'.format(stage,ident) for stage,ident in rows),encoding='utf-8')
    runtime=Path(out)/'runtime'
    source=PROTOTYPE
    if not source.is_file():raise ValueError('Health monitor source is missing')
    shutil.copy2(source,runtime/source.name)
    # The packaged helper is compiled and self-tested during candidate preparation.
    helper=SOURCE/HELPER
    if not helper.is_file():raise ValueError('Health monitor executable is missing')
    shutil.copy2(helper,runtime/HELPER)
    report.update(helper=HELPER,helper_sha256=sha(runtime/HELPER),
                  source_sha256=sha(runtime/source.name),target_file=path.name,
                  target_sha256=sha(path),target_count=len(rows),
                  stages=sorted({stage for stage,_ in rows}),
                  hidden_aumaan=hidden_aumaan,
                  native_special_bosses=boss>1,
                  target_format=3,native_boss_mode_supported=native_story,
                  runtime_log='health-multiplier.log')
    return report
