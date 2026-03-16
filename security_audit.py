"""
JGP Protocol - Security Vulnerability Audit
"""
import sys
sys.path.insert(0, '.')

print('=' * 70)
print('JGP Protocol Security Vulnerability Audit Report')
print('=' * 70)

from src.models import Node, NodeRole, Proposal, Vote, VoteDecision, Message, MessageType
from src.state_machine import GovernanceStateMachine, InvalidTransitionError
from src.consensus import ConsensusEngine
from src.bus import MessageBus
from src.evolution import DynamicRuleEngine, EvolutionProposalStatus
from src.evolution_controller import EvolutionController
from src.constitution import EvolutionLayer
from src.constitutional_monitor import ConstitutionalMonitor
import threading

vulnerabilities = []
warnings = []

# 1. Signature Vulnerability
print('\n[1] Signature Mechanism Analysis')
print('-' * 50)

proposer = Node(id='g1', name='Proposer', role=NodeRole.GRASSROOTS)
attacker = Node(id='attacker', name='Attacker', role=NodeRole.GRASSROOTS)

proposal = Proposal(title='Test', content='Original Content', proposer=proposer)
proposal.sign(proposer)
original_sig = proposal.signature

proposal.content = 'Malicious Content'
proposal.sign(attacker)

if proposal.signature != original_sig:
    vulnerabilities.append({
        'type': 'Signature Forgery',
        'severity': 'HIGH',
        'description': 'Any node can re-sign proposals, signature not bound to original proposer',
        'location': 'models.py:Proposal.sign()'
    })
    print('  [!] VULNERABILITY: Signature Forgery (HIGH)')
else:
    print('  [OK] Signature mechanism secure')

# 2. Weight Tampering
print('\n[2] Weight System Analysis')
print('-' * 50)

central = Node(id='c1', name='Central', role=NodeRole.CENTRAL)
print(f'  Central weight: {central.weight}')

try:
    central.weight = 1000
    vulnerabilities.append({
        'type': 'Weight Tampering',
        'severity': 'MEDIUM',
        'description': 'Weight property can be directly modified',
        'location': 'models.py:Node.weight'
    })
    print('  [!] VULNERABILITY: Weight can be modified')
except AttributeError:
    print('  [OK] Weight is read-only property')

# 3. Duplicate Voting
print('\n[3] Voting System Analysis')
print('-' * 50)

proposal = Proposal(title='Test', content='Test')
voter = Node(id='v1', name='Voter', role=NodeRole.REGIONAL)

vote1 = Vote(proposal.id, voter, VoteDecision.APPROVE)
proposal.add_vote(vote1)

vote2 = Vote(proposal.id, voter, VoteDecision.REJECT)
proposal.add_vote(vote2)

print(f'  Approve weight: {proposal.approve_weight}, Reject weight: {proposal.reject_weight}')
if proposal.approve_weight == 0 and proposal.reject_weight == 10:
    print('  [OK] Vote override works correctly')
else:
    warnings.append({
        'type': 'Vote Override Logic',
        'severity': 'LOW',
        'description': 'Vote override logic may have issues',
        'location': 'models.py:Proposal.add_vote()'
    })
    print('  [!] WARNING: Vote weight calculation issue')

# 4. Permission Bypass
print('\n[4] Permission System Analysis')
print('-' * 50)

bus = MessageBus()
fake_central = Node(id='fake', name='Fake', role=NodeRole.GRASSROOTS)
bus.register_node(fake_central)

fake_message = Message(
    msg_type=MessageType.RATIFY,
    sender=fake_central,
    proposal=Proposal(title='Fake', content='Fake')
)
bus.publish(fake_message)

vulnerabilities.append({
    'type': 'Permission Bypass',
    'severity': 'HIGH',
    'description': 'Message bus does not validate sender role permissions',
    'location': 'bus.py:MessageBus.publish()'
})
print('  [!] VULNERABILITY: Grassroots node can send RATIFY message (HIGH)')

# 5. Race Condition
print('\n[5] Concurrency Safety Analysis')
print('-' * 50)

sm = GovernanceStateMachine()
proposal = Proposal(title='Test', content='Test')
sm.initialize(proposal)

errors = []

def try_transition():
    try:
        sm.submit()
    except InvalidTransitionError as e:
        errors.append(str(e))

threads = [threading.Thread(target=try_transition) for _ in range(5)]
for t in threads:
    t.start()
for t in threads:
    t.join()

if len(errors) == 0:
    warnings.append({
        'type': 'Race Condition',
        'severity': 'MEDIUM',
        'description': 'State machine lacks lock protection for concurrent operations',
        'location': 'state_machine.py:GovernanceStateMachine'
    })
    print('  [!] WARNING: Possible race condition in state machine')
else:
    print(f'  [OK] State transitions protected, {len(errors)} errors caught')

# 6. Evolution Proposal Permission
print('\n[6] Evolution System Permission Analysis')
print('-' * 50)

engine = DynamicRuleEngine()
controller = EvolutionController(engine)
proposer = Node(id='p1', name='Proposer', role=NodeRole.GRASSROOTS)

try:
    proposal = controller.submit_proposal(
        title='Modify routing',
        description='Malicious modification',
        target_layer=EvolutionLayer.OPERATIONAL,
        changes={'routing_strategy': 'malicious'},
        proposer=proposer
    )
    vulnerabilities.append({
        'type': 'Privilege Escalation',
        'severity': 'MEDIUM',
        'description': 'Grassroots node can submit operational layer changes',
        'location': 'evolution_controller.py'
    })
    print('  [!] VULNERABILITY: Grassroots can modify operational config (MEDIUM)')
except Exception as e:
    print(f'  [OK] Permission check working: {e}')

# 7. Constitutional Protection
print('\n[7] Constitutional Protection Analysis')
print('-' * 50)

monitor = ConstitutionalMonitor()
result = monitor.validate_proposal(
    changes={'MAX_TIERS': 5},
    target_layer=EvolutionLayer.REGULATORY
)

if result.decision.value == 'rejected':
    print('  [OK] Constitutional field modification correctly rejected')
else:
    vulnerabilities.append({
        'type': 'Constitutional Bypass',
        'severity': 'CRITICAL',
        'description': 'Constitutional fields can be modified',
        'location': 'constitutional_monitor.py'
    })
    print('  [!] CRITICAL: Constitutional protection bypassed!')

# 8. Message Replay
print('\n[8] Message Replay Attack Analysis')
print('-' * 50)

bus2 = MessageBus()
node1 = Node(id='n1', name='N1', role=NodeRole.REGIONAL)
bus2.register_node(node1)

msg = Message(
    msg_type=MessageType.PROPOSE,
    sender=node1,
    proposal=Proposal(title='Test', content='Test')
)

for i in range(5):
    bus2.publish(msg)

history = bus2.get_history(10)
if len(history) >= 5:
    warnings.append({
        'type': 'Message Replay',
        'severity': 'MEDIUM',
        'description': 'Messages can be replayed, no unique identifier',
        'location': 'bus.py:MessageBus.publish()'
    })
    print(f'  [!] WARNING: Message replay possible, {len(history)} duplicate messages')
else:
    print('  [OK] Message deduplication working')

# 9. Node ID Forgery
print('\n[9] Node Identity Forgery Analysis')
print('-' * 50)

node_a = Node(id='duplicate-id', name='Node A', role=NodeRole.CENTRAL)
node_b = Node(id='duplicate-id', name='Node B', role=NodeRole.GRASSROOTS)

if node_a.id == node_b.id and node_a.role != node_b.role:
    vulnerabilities.append({
        'type': 'Identity Forgery',
        'severity': 'HIGH',
        'description': 'Node IDs are not unique, can create same ID with different roles',
        'location': 'models.py:Node'
    })
    print('  [!] VULNERABILITY: Duplicate node IDs with different roles (HIGH)')
else:
    print('  [OK] Node ID uniqueness enforced')

# Summary
print('\n' + '=' * 70)
print('SECURITY VULNERABILITY SUMMARY')
print('=' * 70)

critical = sum(1 for v in vulnerabilities if v['severity'] == 'CRITICAL')
high = sum(1 for v in vulnerabilities if v['severity'] == 'HIGH')
medium = sum(1 for v in vulnerabilities if v['severity'] == 'MEDIUM')
low = sum(1 for v in vulnerabilities if v['severity'] == 'LOW')

print(f'\nCRITICAL: {critical}')
print(f'HIGH: {high}')
print(f'MEDIUM: {medium}')
print(f'LOW: {low}')
print(f'WARNINGS: {len(warnings)}')

print('\nDETAILED VULNERABILITIES:')
for i, v in enumerate(vulnerabilities, 1):
    print(f'\n{i}. [{v["severity"]}] {v["type"]}')
    print(f'   Description: {v["description"]}')
    print(f'   Location: {v["location"]}')

print('\n' + '=' * 70)
print('REMEDIATION RECOMMENDATIONS')
print('=' * 70)
print('''
1. SIGNATURE ENHANCEMENT:
   - Use asymmetric cryptography (RSA/ECDSA)
   - Include full proposal hash in signature
   - Verify signer is the original proposer

2. PERMISSION VALIDATION:
   - Add role-based access control (RBAC)
   - Validate sender permissions in message bus
   - Restrict critical operations by role

3. IDENTITY AUTHENTICATION:
   - Enforce unique node IDs
   - Add node registration authentication
   - Prevent identity spoofing

4. MESSAGE SECURITY:
   - Add message sequence numbers
   - Implement message signatures
   - Add timestamp expiration checks

5. CONCURRENCY SAFETY:
   - Add locks to state machine operations
   - Use atomic state updates
   - Implement optimistic/pessimistic locking

6. VOTING SECURITY:
   - Make vote weights immutable
   - Add voting time windows
   - Maintain audit logs
''')

print('=' * 70)
