# **Engineering the Autonomous Enterprise: Technical Architecture, Performance Benchmarks, and Implementation Frameworks for Distributed Agentic AI Systems**

The transition from passive, prompt-driven large language model interactions to autonomous, reasoning-capable agents marks a fundamental shift in enterprise computing architecture.1 Modern agentic systems are increasingly designed as distributed networks of specialized entities that must collaborate, access tools, and ingest data with sub-millisecond precision.3 This evolution necessitates an underlying infrastructure—a "nervous system"—that prioritizes zero-copy data transport, standardized interoperability protocols, and robust state management to ensure that multi-agent collaboration remains both performant and governable.2 The following technical report provides an exhaustive analysis of the modular design, implementation strategies, and performance evaluation frameworks required to sustain high-stakes, real-time agentic operations within a production environment.

## **Zero-Copy Inter-Process Communication Modules: The Foundation of Real-Time Reasoning**

At the core of any high-performance distributed agentic system lies the inter-process communication (IPC) module. Traditional IPC mechanisms, which often rely on message copying between user-space and kernel-space, introduce significant non-deterministic latency that can derail the reasoning loops of autonomous agents, particularly in volatile domains like high-frequency trading or edge-based robotics.8 To mitigate these overheads, systems are increasingly adopting "true zero-copy" shared memory architectures.8

### **Architectural Design and Implementation of iceoryx2**

The iceoryx2 framework represents a decentralized, service-based evolution of IPC, eliminating the central daemon requirement of its predecessor and enabling more resilient scaling.12 Its implementation is rooted in a shared memory paradigm where data is produced once in a region accessible to all endpoints, and subsequent "transfers" consist solely of sharing memory offsets.8

When a publisher is initialized in iceoryx2, the system utilizes the POSIX shm\_open utility to create a shared memory object, which is then resized via ftruncate and mapped into the process's virtual address space using mmap.8 Unlike traditional systems where the user provides a buffer to the IPC layer, the iceoryx2 framework provides the memory. A publisher must "loan" an uninitialized sample from its data segment, which is managed by a lock-free pool allocator.8 This allocator partitions the shared segment into fixed-size "chunks," ensuring ![][image1] allocation time and preventing memory fragmentation, which is vital for maintaining predictable tail latencies in real-time agents.8

| Feature | Eclipse iceoryx (v1) | iceoryx2 |
| :---- | :---- | :---- |
| Core Language | C++ | Rust |
| Central Daemon | Required (Roudis) | Decentralized / No Daemon |
| Messaging Patterns | Pub/Sub, Request/Response | Pub/Sub, Req/Res, Blackboard |
| Zero-Copy | True Zero-Copy | True Zero-Copy |
| Extension Support | Limited | Modular (GPUs, Hypervisors) |

The implementation of the transfer mechanism relies on relative pointers (iox::RelativePointer) or offsets rather than absolute memory addresses.8 This is necessary because each process mapping a shared memory segment may do so at a different base address in its virtual address space.8 When a sample is "sent," the publisher calculates the offset from the base of its segment and transfers this index to subscribers via a lock-free queue. The subscriber then reconstructs the local pointer by adding the offset to its own mapping of that segment.8

### **ZeroIPC and the Codata Computational Substrate**

While iceoryx2 focuses on the transport of data, ZeroIPC reimvisions shared memory as an "active computational substrate".15 This module implements the "Codata" philosophy, treating shared memory as a space for holding computation itself through primitives like Futures and Lazy values.15

1. **Future Implementation:** ZeroIPC Futures allow for cross-process async/await patterns without serialization.15 They are designed with single-assignment properties and support multiple readers, allowing many processes to wait for a result being computed by a specialized agent in a different process.15  
2. **Lazy Values:** These defer expensive work and share memoized results across processes. If a "Reasoning Agent" calculates a complex plan, it can store the result in a Lazy structure in shared memory; subsequent "Execution Agents" can access the result without triggering re-computation.15  
3. **Reactive Streams:** ZeroIPC implements lock-free ring buffers that support functional operators like map, filter, and fold directly across process boundaries.15 This enables a high-throughput pipeline where, for example, a "Sensor Agent" emits raw data and a "Filter Agent" transforms it into a structured format within the same shared memory segment.15

| Codata Primitive | Logical Property | System Implementation |
| :---- | :---- | :---- |
| Future | Write-once, read-many | Lock-free status flags and atomic result pointers |
| Lazy | Memoized computation | Shared mutex/state for first-access execution |
| Stream | Backpressure-aware | Ring buffers with atomic CAS index management |
| Channel | CSP-style concurrency | Lock-free queues for structured delegation |

The performance of ZeroIPC is characterized by ![][image1] bump allocation and array access speeds identical to native memory.15 By utilizing C++23 features and a pure C99 core for the low-level transport, ZeroIPC provides a language-agnostic interface where Python agents can consume data produced by C++ agents with zero overhead.15

## **The Agentic Data Plane: High-Performance Streaming and Governance**

For distributed agentic AI to scale within an enterprise, the data transport layer must be integrated into a unified "Agentic Data Plane" (ADP) that provides context, connectivity, and governance.2 Redpanda's implementation of the ADP leverages its C++ Seastar architecture to provide the necessary throughput and sub-millisecond tail latencies.6

### **Seastar Architecture and Thread-per-Core Design**

Redpanda's performance is fundamentally tied to the Seastar framework, which employs a "shared-nothing" and "thread-per-core" design.6 In this model, the system pins each application thread to a specific CPU core to eliminate context switching and minimize kernel-space overhead.6 Each core manages its own memory and network resources independently, reducing contention and cache synchronization issues that plague traditional multi-threaded architectures.6

This architectural choice is critical for agentic systems that must process high-velocity streams—such as tick data in finance—while maintaining a deterministic reaction time.9 By avoiding the Java Virtual Machine (JVM) and its associated garbage collection pauses, Redpanda provides consistently low latencies, often achieving ![][image2] lower P99 tail latencies compared to traditional Kafka implementations.6

### **The a2a\_message Processor and Redpanda Connect**

The implementation of agentic workflows within the ADP relies on "Redpanda Connect" and its a2a\_message processor.20 This processor allows a streaming pipeline to invoke AI agents for every event in a stream, enabling automated, high-volume AI reasoning.20

* **Integration Patterns:** The ADP supports multiple patterns, including pipeline-initiated (where the data stream triggers the agent) and agent-initiated (where the agent uses tools to pull context).20 For high-volume stream processing, such as real-time fraud detection, the pipeline-initiated pattern is preferred to minimize the wait-time of the reasoning loop.20  
* **Governance via Transcripts:** Every action taken by an agent is recorded in an immutable end-to-end execution log known as a "Transcript".2 These transcripts use TLA+ correctness proofs to ensure auditability, which is a non-negotiable requirement for agents operating in regulated industries like finance or healthcare.2  
* **AI Tokens and Authentication:** Access to the data plane is governed by specialized "AI Tokens," which provide a distinct identity for each agent.16 These tokens enable fine-grained Role-Based Access Control (RBAC) and maintain an audit trail of which agent accessed which data source or tool.2

| Comparison Metric | Redpanda (C++) | Apache Kafka (JVM) |
| :---- | :---- | :---- |
| Core Framework | Seastar (Shared-nothing) | Multi-threaded (Shared-memory) |
| Garbage Collection | None (Deterministic) | Stop-the-world pauses |
| Consensus Protocol | Raft (Native) | Raft / ZooKeeper |
| Infrastructure Model | Single Binary | Multi-component |
| Average Latency (P99) | ![][image3] ms | ![][image4] ms |

## **Standardizing Agent Interactions: Vertical and Horizontal Protocol Modules**

To enable a "multiplayer" mode for AI agents where specialized entities can collaborate across organizational and vendor boundaries, two pivotal standards have emerged: the Model Context Protocol (MCP) and the Agent-to-Agent (A2A) protocol.3

### **Model Context Protocol (MCP): Standardizing Tool Access**

Developed by Anthropic, MCP provides a vertical integration layer, standardizing how AI applications (MCP Clients) connect to external tools and data (MCP Servers).3 The protocol is built on JSON-RPC 2.0 and supports both local (stdio) and remote (HTTP/SSE) transports.23

The implementation of an MCP server involves registering capabilities through an initialization handshake.24 During this process, the client and server negotiate protocol versions and declare supported features, such as the ability to send notifications when available tools change.24

1. **Tool Invocations:** Agents use MCP to call executable functions. A tools/call request includes the tool name and arguments validated against a zod or JSON schema.23  
2. **Sampling Controls:** MCP includes a unique "Sampling" feature that allows a server to request the host's LLM to perform a specific reasoning task without requiring the server to manage its own LLM SDK.23  
3. **Trust Boundaries:** A core design principle of MCP is isolation; servers cannot read the entire conversation history, which remains with the host application.24 This prevents context leakage between multiple specialized tool-servers.24

### **Agent-to-Agent (A2A) Protocol: Standardizing Collaboration**

The A2A protocol, defined by Google Cloud, focuses on horizontal integration—how agents communicate, coordinate, and delegate tasks to one another.3 A2A treats agents as standalone services over a network, making it ideal for microservices architectures.25

The implementation of A2A relies on "Agent Cards"—self-describing metadata that agents publish to advertise their skills, addresses, and security requirements.3 When a "Root Agent" receives a user request it cannot solve alone, it reviews the Agent Cards of available remote agents to identify the best collaborator.3

Python

\# Implementation of A2A Exposure in Python ADK  
from google.adk.a2a.utils.agent\_to\_a2a import to\_a2a

\# Existing agent definition  
root\_agent \= Agent(  
    model='gemini-2.0-flash',  
    name='research\_coordinator',  
    instruction='Coordinate sub-agents to compile a report.'  
)

\# Expose as A2A service  
a2a\_app \= to\_a2a(root\_agent, port=8001)

The A2A workflow is task-oriented. A client agent initiates a Task by sending a description to a remote agent.3 The remote agent then progresses through a lifecycle: Input-Required, Processing, and finally Completed or Failed.3 This structured approach ensures that complex workflows involving multiple agents are manageable and predictable.3

| Integration Dimension | Model Context Protocol (MCP) | Agent-to-Agent (A2A) |
| :---- | :---- | :---- |
| Primary Focus | Vertical (Agent-to-Tool) | Horizontal (Agent-to-Agent) |
| Standard Transport | stdio / HTTP / SSE | HTTP / JSON-RPC |
| Core Primitive | Resources, Tools, Prompts | Tasks, Agent Cards, Artifacts |
| Key Benefit | Secure tool reusability | Framework-agnostic collaboration |
| Origin | Anthropic | Google |

## **Serverless State Management and Rehydration for MSK-Triggered Agents**

In distributed systems where agents are deployed as serverless functions (e.g., AWS Lambda) triggered by Kafka events, maintaining state across discrete invocations is a significant challenge.26 Unlike traditional consumers, serverless functions are stateless and ephemeral, requiring a "state rehydration" strategy.26

### **Design of Idempotent State Rehydration**

To prevent duplicate processing—a common issue in Kafka's at-least-once delivery model—the implementation of serverless agents often utilizes a persistence layer like Amazon DynamoDB.26 This is achieved through an "Idempotency Utility" that tracks the state of each unique message ID.26

When a Lambda function is triggered by an MSK event, it follows a structured execution flow:

1. **Validation:** The agent checks if the message ID already exists in the DynamoDB persistence store.26  
2. **Locking:** If the ID is new, the record is marked as IN\_PROGRESS with a TTL (Time-to-Live) to prevent concurrent executions during timeouts.26  
3. **Rehydration:** The agent retrieves relevant session context or user history from DynamoDB or a KTable materialized view.26  
4. **Execution:** The agent performs its reasoning or task.  
5. **Finalization:** Upon success, the result is stored in DynamoDB, and the status is updated to COMPLETED. Subsequent retries for the same message ID will return the stored result without re-executing the handler.26

### **Benchmarking State Rehydration Latency**

A critical trade-off in agentic design is the choice of storage for state rehydration. Benchmarks comparing DynamoDB, Redis, and DynamoDB Accelerator (DAX) indicate that for most workloads, baseline DynamoDB on-demand is sufficiently performant, provided the access pattern is a point lookup.30

| Cache Strategy | P95 Latency (50 RPS) | P95 Latency (200 RPS) | Performance Outcome |
| :---- | :---- | :---- | :---- |
| Baseline (DynamoDB) | 63 ms | 63 ms | Highly consistent, scales well |
| Redis (ElastiCache) | 70 ms | 70 ms | Added network hop, no gain |
| DAX (Undersized) | ![][image5] ms | Saturation | CPU-bound, queueing failure |

The data suggests that for agentic applications, latency is often dominated by network distance and managed service overhead rather than the database access time itself.30 Therefore, introducing a cache like Redis may reduce pressure on the database but not necessarily improve end-to-end latency.30

## **End-to-End Demonstrating Examples: Titan Mode and Real-Time Business Insights**

To illustrate the synergy of these modules, we examine two production-level examples: the "Titan Mode" for financial trading and the "ResQConnect" platform for disaster response.5

### **Example 1: High-Frequency Financial Trading Assistant (Titan Mode)**

In a financial trading context, agents must process tick-by-tick data and execute trades within milliseconds.9 The architecture for such a system separates the high-velocity "reactive" path from the slower "reasoning" path.10

* **The Reactive Path:** Tick data is ingested via WebSockets and normalized into a Redpanda bus.10 A C++ agent using iceoryx2 monitors the stream for specific triggers (e.g., arbitrage opportunities).5  
* **The Reasoning Path:** If the C++ agent detects a complex pattern, it initiates an A2A task with a "Strategy Agent".3 This agent uses MCP to pull historical volatility patterns from an on-premises database.7  
* **Titan Mode Execution:** To minimize decision loop latency, the system uses "Titan Mode"—a distilled, quantized neural network optimized for microsecond inference.9 The LLM acts as a hypothesis generator, but a deterministic risk engine with strict invariants has veto power over execution.10

### **Example 2: ResQConnect Disaster Response Platform**

ResQConnect is a multi-agent platform designed for resilient disaster response, utilizing an agentic Retrieval-Augmented Generation (RAG) workflow.34

* **Implementation:** Specialized agents extract metadata, refine queries, and generate task plans using a curated hazard-specific knowledge base.34  
* **Performance Gain:** In flood and landslide scenarios, the multi-agentic approach improved task-quality scores by ![][image6] points over standard RAG baselines and reduced solver calls by up to ![][image7] compared to continuous re-optimization.34 This demonstrates that agent collaboration can significantly improve outcome accuracy while reducing computational costs.34

## **Benchmark-Based Stress Tests: Latency, Throughput, and Scaling Limits**

To ensure the reliability of distributed agentic systems, they must be subjected to stress tests that evaluate not just task completion, but "trajectory accuracy" and tail latency stability.35

### **The Agent-X Benchmark Framework**

Agent-X is a benchmark designed to analyze the full reasoning trajectory of an agent, rather than just its final answer.36 It measures success across three failure points: grounding, tool selection, and argument structure.36

| Metric | Definition | Critical Failure Point |
| :---- | :---- | :---- |
| Grounding Score (Gs) | Ability to reference visual/text context | Skipping frame-by-frame reasoning |
| Tool Precision (Tp) | Correct tool selection | Hallucinating unregistered tools |
| Tool Accuracy (Ta) | Correct tool arguments | Violating JSON schemas |

Stress testing on flagship models (e.g., GPT-4o) reveals that "video reasoning" is the most brittle modality; agents frequently fail to track "who is where" across frames or align tool calls to the correct time index.36 This highlights the need for stricter typed I/O and temporal metrics in the transport layer.36

### **Hardware-Level Latency Optimization Tests**

In zero-copy IPC systems like iceoryx2, the measured latency can be significantly affected by low-level OS configurations.38 Benchmarks conducted on AMD and Intel hardware suggest the following optimizations:

1. **CPU Scaling Governor:** Setting the governor to performance (via /sys/devices/system/cpu/cpu\*/cpufreq/scaling\_governor) reduces latency variance from ![][image8] ns to ![][image9] ns.38  
2. **Process Affinity:** Tying agents to specific physical cores using hyper-threading affinity can lower latency by ![][image10] ns, as it reduces the need for cross-core cache synchronization.38  
3. **Warmup Periods:** A warmup time of at least ![][image11] ms is required to ramp up CPU frequency; without it, initial measurements can be distorted by as much as ![][image12] ns.38

## **Ablation Studies: Isolating Module Performance Drivers**

Ablation studies are performed to understand the impact of individual design choices—such as the programming language of the runtime or the choice of context integration—on the overall reasoning speed and effectiveness of the agent.39

### **Study 1: Runtime Performance (C++ vs. Python)**

A comparative analysis of Python and C++ for AI model deployment reveals that while Python is favored for its ecosystem, C++ remains essential for real-time systems.42

* **Observation:** Removing the C++ optimized transport layer and reverting to standard Python-based serialization results in a ![][image13] increase in latency for large payloads like sensor data frames.8  
* **Result:** C++ implementations consistently outperform Python in inference speed and memory management efficiency, particularly when hardware accelerators (GPUs/FPGAs) are involved.9

### **Study 2: Contextual Component Ablation (Mpco)**

The Mpco framework (Meta-Prompting for Code Optimization) identifies that "comprehensive context integration" is the most critical driver for effective agentic reasoning.40

| Ablated Component | Description | Impact on Optimization Success |
| :---- | :---- | :---- |
| Mpco NP | No project context | Significant drop in relevance |
| Mpco NT | No task context | Agent fails to understand constraints |
| Mpco NL | No LLM context | Poor adaptation to model characteristics |

The ablation results confirm that agents require project-level context (e.g., project name, description, primary languages) to generate genuine algorithmic enhancements rather than trivial code quality improvements.40

### **Study 3: Vulnerability Detection Generalization (VulnLLM-R)**

Ablation studies on the VulnLLM-R reasoning model show that generalizability to unseen languages (e.g., from Python/C++ to Java) is derived from customized reasoning-based training rather than the model's pre-existing knowledge.39 Removing the "step-by-step reasoning" requirement caused the model's performance to drop significantly, proving that for complex security tasks, the agent's "thinking trajectory" is more important than its raw parameter count.39

## **Conclusion**

The architecture of a high-performance distributed agentic AI system is a multi-layered engineering challenge that begins at the hardware interface and extends to cross-framework communication protocols. True zero-copy transport via iceoryx2 or ZeroIPC provides the sub-microsecond foundation necessary for real-time reasoning, while the Agentic Data Plane in Redpanda offers the throughput and immutable auditing required for enterprise-scale deployments.2 By standardizing interactions through MCP and A2A, organizations can move away from siloed, bespoke AI solutions toward a collaborative, multi-agentic ecosystem.3 Finally, rigorous stress testing using benchmarks like Agent-X and detailed ablation studies are essential to identify and mitigate the temporal and logical brittle points that currently limit the production readiness of autonomous agents.36 The integration of these modules enables the creation of an "autonomous workforce" capable of handling high-stakes processes with deterministic precision.2

#### **Works cited**

1. 🧠 Architecting the Agentic Enterprise: MCP, AI Gateway & A2A at the Core | by Vimal Dwarampudi | Medium, accessed February 28, 2026, [https://vimal-dwarampudi.medium.com/mcp-ai-gateway-a2a-the-architecture-behind-agentic-enterprises-430a82381400](https://vimal-dwarampudi.medium.com/mcp-ai-gateway-a2a-the-architecture-behind-agentic-enterprises-430a82381400)  
2. Agentic Data Plane | Redpanda, accessed February 28, 2026, [https://www.redpanda.com/agentic-data-plane](https://www.redpanda.com/agentic-data-plane)  
3. MCP (Model Context Protocol) vs A2A (Agent-to-Agent Protocol) Clearly Explained \- Clarifai, accessed February 28, 2026, [https://www.clarifai.com/blog/mcp-vs-a2a-clearly-explained](https://www.clarifai.com/blog/mcp-vs-a2a-clearly-explained)  
4. MCP \+ A2A: The TCP/IP Moment for AI Agents | by Micheal Lanham | Feb, 2026, accessed February 28, 2026, [https://medium.com/@Micheal-Lanham/mcp-a2a-the-tcp-ip-moment-for-ai-agents-bf1927112b07](https://medium.com/@Micheal-Lanham/mcp-a2a-the-tcp-ip-moment-for-ai-agents-bf1927112b07)  
5. Multi-Agent AI Assistant for Real-Time Business Insights \- ResearchGate, accessed February 28, 2026, [https://www.researchgate.net/publication/398752527\_Multi-Agent\_AI\_Assistant\_for\_Real-Time\_Business\_Insights](https://www.researchgate.net/publication/398752527_Multi-Agent_AI_Assistant_for_Real-Time_Business_Insights)  
6. Redpanda vs. Kafka: comparing architectures, capabilities, and ..., accessed February 28, 2026, [https://quix.io/blog/redpanda-vs-kafka-comparison](https://quix.io/blog/redpanda-vs-kafka-comparison)  
7. MCP vs A2A: A Guide to AI Agent Communication Protocols \- Auth0, accessed February 28, 2026, [https://auth0.com/blog/mcp-vs-a2a/](https://auth0.com/blog/mcp-vs-a2a/)  
8. Implementing True Zero-Copy Communication with iceoryx2 \- ekxide Blog, accessed February 28, 2026, [https://ekxide.io/blog/how-to-implement-zero-copy-communication/](https://ekxide.io/blog/how-to-implement-zero-copy-communication/)  
9. How can AI agents achieve low-latency decision-making in financial transactions?, accessed February 28, 2026, [https://www.tencentcloud.com/techpedia/126664](https://www.tencentcloud.com/techpedia/126664)  
10. How do you build an AI trading assistant that needs live crypto prices and on-chain data?, accessed February 28, 2026, [https://www.reddit.com/r/ethdev/comments/1pif3pj/how\_do\_you\_build\_an\_ai\_trading\_assistant\_that/](https://www.reddit.com/r/ethdev/comments/1pif3pj/how_do_you_build_an_ai_trading_assistant_that/)  
11. Eclipse iceoryx™ \- true zero-copy inter-process-communication \- GitHub, accessed February 28, 2026, [https://github.com/eclipse-iceoryx/iceoryx](https://github.com/eclipse-iceoryx/iceoryx)  
12. iceoryx.io: Home, accessed February 28, 2026, [https://iceoryx.io/](https://iceoryx.io/)  
13. iceoryx/doc/shared-memory-communication.md at main \- GitHub, accessed February 28, 2026, [https://github.com/eclipse-iceoryx/iceoryx/blob/main/doc/shared-memory-communication.md](https://github.com/eclipse-iceoryx/iceoryx/blob/main/doc/shared-memory-communication.md)  
14. How to improve shared memory utilization in dynamic mode? · eclipse-iceoryx iceoryx2 · Discussion \#959 \- GitHub, accessed February 28, 2026, [https://github.com/eclipse-iceoryx/iceoryx2/discussions/959](https://github.com/eclipse-iceoryx/iceoryx2/discussions/959)  
15. ZeroIPC: Transforming Shared Memory into an Active Computational Substrate | metafunctor, accessed February 28, 2026, [https://metafunctor.com/post/2025-01-zeroipc/](https://metafunctor.com/post/2025-01-zeroipc/)  
16. Glossary | Redpanda Cloud, accessed February 28, 2026, [https://docs.redpanda.com/redpanda-cloud/reference/glossary/](https://docs.redpanda.com/redpanda-cloud/reference/glossary/)  
17. Redpanda vs Kafka overview, accessed February 28, 2026, [https://www.redpanda.com/compare/redpanda-vs-kafka](https://www.redpanda.com/compare/redpanda-vs-kafka)  
18. Redpanda vs. Apache Kafka: A Deep Dive into Modern Event Streaming Platforms \- AutoMQ, accessed February 28, 2026, [https://www.automq.com/blog/redpanda-vs-apache-kafka-event-streaming](https://www.automq.com/blog/redpanda-vs-apache-kafka-event-streaming)  
19. Redpanda vs Kafka \- A Detailed Comparison \- Ksolves, accessed February 28, 2026, [https://www.ksolves.com/blog/big-data/redpanda-vs-kafka-a-detailed-comparison](https://www.ksolves.com/blog/big-data/redpanda-vs-kafka-a-detailed-comparison)  
20. Integration Patterns Overview | Redpanda Cloud, accessed February 28, 2026, [https://docs.redpanda.com/redpanda-cloud/ai-agents/agents/integration-overview/](https://docs.redpanda.com/redpanda-cloud/ai-agents/agents/integration-overview/)  
21. Redpanda Agentic Data Plane Overview, accessed February 28, 2026, [https://docs.redpanda.com/redpanda-cloud/ai-agents/adp-overview/](https://docs.redpanda.com/redpanda-cloud/ai-agents/adp-overview/)  
22. Understanding A2A, ACP, and MCP in the Agentic AI World Through the Lens of Human Communication \- Dev.to, accessed February 28, 2026, [https://dev.to/sreeni5018/understanding-a2a-acp-and-mcp-in-the-agentic-ai-world-through-the-lens-of-human-communication-2a1g](https://dev.to/sreeni5018/understanding-a2a-acp-and-mcp-in-the-agentic-ai-world-through-the-lens-of-human-communication-2a1g)  
23. Model Context Protocol, accessed February 28, 2026, [https://modelcontextprotocol.io/introduction](https://modelcontextprotocol.io/introduction)  
24. A Deep Dive into Model Context Protocol (MCP) and Agent-to-Agent (A2A) Communication for Advanced AI Systems \- Amit, accessed February 28, 2026, [https://cloudedponderings.medium.com/a-deep-dive-into-model-context-protocol-mcp-and-agent-to-agent-a2a-communication-for-advanced-f65b3ac016ea](https://cloudedponderings.medium.com/a-deep-dive-into-model-context-protocol-mcp-and-agent-to-agent-a2a-communication-for-advanced-f65b3ac016ea)  
25. Index \- Agent Development Kit (ADK) \- Google, accessed February 28, 2026, [https://google.github.io/adk-docs/](https://google.github.io/adk-docs/)  
26. Kafka Consumer \- Powertools for AWS Lambda (Java), accessed February 28, 2026, [https://docs.aws.amazon.com/powertools/java/latest/utilities/kafka/](https://docs.aws.amazon.com/powertools/java/latest/utilities/kafka/)  
27. Using Lambda with Apache Kafka \- AWS Documentation, accessed February 28, 2026, [https://docs.aws.amazon.com/lambda/latest/dg/with-kafka-esm.html](https://docs.aws.amazon.com/lambda/latest/dg/with-kafka-esm.html)  
28. Creating a serverless Apache Kafka publisher using AWS Lambda | AWS Compute Blog, accessed February 28, 2026, [https://aws.amazon.com/blogs/compute/creating-a-serverless-apache-kafka-publisher-using-aws-lambda/](https://aws.amazon.com/blogs/compute/creating-a-serverless-apache-kafka-publisher-using-aws-lambda/)  
29. Trigger AWS Lambda Functions Directly from an Apache Kafka Topic \- Confluent, accessed February 28, 2026, [https://www.confluent.io/blog/serverless-kafka-streaming-with-confluent-cloud-and-aws-lambda/](https://www.confluent.io/blog/serverless-kafka-streaming-with-confluent-cloud-and-aws-lambda/)  
30. Redis vs DynamoDB vs DAX: I Benchmarked AWS Caching Performance (The Results Were Unexpected) | by Matia Rašetina | Feb, 2026, accessed February 28, 2026, [https://aws.plainenglish.io/redis-vs-dynamodb-vs-dax-i-benchmarked-aws-caching-performance-the-results-were-unexpected-34f7d3619da4](https://aws.plainenglish.io/redis-vs-dynamodb-vs-dax-i-benchmarked-aws-caching-performance-the-results-were-unexpected-34f7d3619da4)  
31. Is Dynamo Actually More Performant Than RDS? : r/aws \- Reddit, accessed February 28, 2026, [https://www.reddit.com/r/aws/comments/1iwq68z/is\_dynamo\_actually\_more\_performant\_than\_rds/](https://www.reddit.com/r/aws/comments/1iwq68z/is_dynamo_actually_more_performant_than_rds/)  
32. How to build real-time analytics on AWS with DynamoDB \- Tinybird, accessed February 28, 2026, [https://www.tinybird.co/blog/dynamodb-real-time-analytics](https://www.tinybird.co/blog/dynamodb-real-time-analytics)  
33. Titan AI \- Future of Deal Execution, accessed February 28, 2026, [http://titanaiagents.com/](http://titanaiagents.com/)  
34. ResQConnect: An AI-Powered Multi-Agentic Platform for Human-Centered and Resilient Disaster Response \- ResearchGate, accessed February 28, 2026, [https://www.researchgate.net/publication/399885245\_ResQConnect\_An\_AI-Powered\_Multi-Agentic\_Platform\_for\_Human-Centered\_and\_Resilient\_Disaster\_Response](https://www.researchgate.net/publication/399885245_ResQConnect_An_AI-Powered_Multi-Agentic_Platform_for_Human-Centered_and_Resilient_Disaster_Response)  
35. Beyond Task Completion: An Assessment Framework for Evaluating Agentic AI Systems, accessed February 28, 2026, [https://arxiv.org/html/2512.12791v2](https://arxiv.org/html/2512.12791v2)  
36. A new stress test for AI agents that plan, look and click \- MBZUAI, accessed February 28, 2026, [https://mbzuai.ac.ae/news/a-new-stress-test-for-ai-agents-that-plan-look-and-click/](https://mbzuai.ac.ae/news/a-new-stress-test-for-ai-agents-that-plan-look-and-click/)  
37. A Multi-Dimensional Framework for Evaluating Enterprise Agentic AI Systems \- arXiv, accessed February 28, 2026, [https://arxiv.org/html/2511.14136v1](https://arxiv.org/html/2511.14136v1)  
38. Benchmarks for iceoryx2 vs other IPC strategies \#435 \- GitHub, accessed February 28, 2026, [https://github.com/eclipse-iceoryx/iceoryx2/discussions/435](https://github.com/eclipse-iceoryx/iceoryx2/discussions/435)  
39. VulnLLM-R: Specialized Reasoning LLM with Agent Scaffold for Vulnerability Detection, accessed February 28, 2026, [https://arxiv.org/html/2512.07533v1](https://arxiv.org/html/2512.07533v1)  
40. Tuning LLM-based Code Optimization via Meta-Prompting: An Industrial Perspective \- arXiv, accessed February 28, 2026, [https://arxiv.org/html/2508.01443v2](https://arxiv.org/html/2508.01443v2)  
41. Walking into the journey of a Ph.D. researcher (5): The ablation study | by Hajar Zankadi, accessed February 28, 2026, [https://medium.com/@hajar.zankadi/walking-into-the-journey-of-a-ph-d-researcher-5-the-ablation-study-ed6a1824e741](https://medium.com/@hajar.zankadi/walking-into-the-journey-of-a-ph-d-researcher-5-the-ablation-study-ed6a1824e741)  
42. Comparative Study of Python and C++ in High-Performance AI Model Deployment, accessed February 28, 2026, [https://mylibindex.com/index.php/home/catalog/book/QITP-IJCS\_05\_02\_002](https://mylibindex.com/index.php/home/catalog/book/QITP-IJCS_05_02_002)  
43. Shared memory for grpc client and server \- Stack Overflow, accessed February 28, 2026, [https://stackoverflow.com/questions/47550894/shared-memory-for-grpc-client-and-server](https://stackoverflow.com/questions/47550894/shared-memory-for-grpc-client-and-server)

[image1]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACgAAAAYCAYAAACIhL/AAAACfElEQVR4Xu2WSUhWURiGv2YjGzWjIqJFhAQtDA1EalHgIoKKalXRiG60SBDDQFeFEFSLNuHCEjetoqBooKJNRa0iQhopCqIWgdE8vi/fvXb+l+vhCn/RwgcehPc7nv+ce89wzUb4/5gOJ2oYYTycqWFeJsDlcDWcLbUs5sDbcKoWInAyN2GlFmIsgmfhA9gJD8EBeBHO+tOsAE7mFtyuhYRJsEXDhDXwKazQQhb74Wu4FY4N8vnwDnwGS4M85bB5fVSQ8XW3wSvwM/wQ1JQLsE9D5Qj8Amu0kLAN/oIdkk8xf8K1kvOJNMEV8IbFB8i3xkks1kLKWvMfP66FAK4xtrkr+R54XzKFyyM2QHIVHtOQcFG/gp/MBzEUk+FP+E7yy/CMZEqeAZ6wISa6z/zJsEEMvkK2eyL5Y/M1GCPPAFvN+5+hBS5iFnZpQWgwb3cuyMbAr7AxyLLIM8D15v0XrMNx5huDhWVhIQMOjO32Bhl3N7OVQZYFB/hRQ2GJeV/cVIPw/OK6olnHRwpnxTYvYUmQV5l3yr8xOECu8RjzzPtapQWuKRZiG+SkeZstki9I8g2SK3kGyFuLfS3UwqmksEkLCbwdvsNmLZjvbP4vD+QYHCDPuRg74A/z+7kA3rM8OngnlkltJ/wGd0sewtferaFwzXwzxZbRQfhCw5RqeM/8yOCT6oIP4SVYF7TLogdel4xwso/Mr0feNJQPoh/WB+1STsPzGobw7l0KN5t/wXCH5oHr760Vbp7hMtp8Muu0UAzYOb982rUwDLiEnpufq38FfjK9h3O1kINp8A3cqIVicwD2apiDo+bfnP+ETliuYQR+qHBDcpmMUHR+A6cJgjGfrXLgAAAAAElFTkSuQmCC>

[image2]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACIAAAAXCAYAAABu8J3cAAABqUlEQVR4Xu2UyysFYRjGX9et2LjlulASiig7pBRlZ2GlLLAgl/wHSmywtZGEElko12ThlpSVjbCgWNiSxALP65uPmWfOnOOw0/nVb3GeOefMMzPvOyIxYkRPPmzn0EUh7IEjsJmO/ZliOApP4Rtc8x7+og7ewD5YD3fhoucbf6QadsBK+CKhiyTAWzjkytLgo4S/g78mqEgLfIcVlB/AHcqSYTZlTB4HTFCRSTFFCihfFfObRFeWCvdhiStz0wmnOGSCisyLKZJJ+ZKTp1OeA49hGeVdcBbGU+4jqMiWhD6hDqvmOvBMLjyB5c7nbjgnZt4iokXWOQSbYk6YQbktUkS5xZbRdV+QH5ZQtMgGh2KuRE/IQ7js5LpBQQyL2a4qPhCOoCJjEvoRbMMnGEe5ZUDMRejMHMn3Y4qIFtHHwNSKKdJI+TlcoczSL96ZyIKH4h9gH0nwFe6Jdx0V/bMzMWts0bl4hg2uzNILZ8S/Hbp1+u4ppfyTJngJ7+CD4z28gCmu7+ngXcNpOAivYJvruEU3a0L8JSw68OMcRoveqRrYKv53SowY/58PIxlWK7Mb088AAAAASUVORK5CYII=>

[image3]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAB4AAAAXCAYAAAAcP/9qAAABJUlEQVR4Xu3TPyiEcRjA8Sc3kJNkNVI6Vv+y2BiUiFss3CAZ7AwYLFIyyCCG25XFcukUO6MJWayKlMHC99fP272/p+u5t6530futz/I8v3rKe0SyspqvBSX06EVareAcb/jBcLhOr3VM40ASHG5Hpx7WKacHRptiHG7DHr7xhTssBi9qdWBDD43Mw265j37xP4YpXKGKwdg71yFm1czKPHyqB38t4Bk3OMYDLsT/hZJmHu7Vg1itKGILM2qXpOjwiF5E9eEEZSwhH2zDxvXAKDo8qheuCTziCKu4xIvU/5buX2RXD43Mw2V0q9mA+G97jXkUsIZ7dNWeNSw6PKYXrmU9iDWHW7ziDEPhumE74g9P6kVaVfCEd3zgU/zn3I4/ysr6P/0CDKk3UiWHZY0AAAAASUVORK5CYII=>

[image4]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAD4AAAAXCAYAAABTYvy6AAACKElEQVR4Xu2WTUgWURSGT5mLIDBc9AtpYVa7SInCki8JhIR2CgkRtBaEcNciCBRtFa1alQtFxBAMyh+yRbgSW7kRbVFRC124MEQUUd+XM18cj9/oNDiD0DzwLObMvXfOGe6cOyIZGRn/G+XwkQ8aLsAW2AEb3L00KIOtsAYeg+dhE3xoBwXsmesV2Am/wg34Yfvtv9yBP0QfXAc/w/5tI5KHOWw6f8MbdpBEzPU6fAyr4KoULrwI/oJtJlYK/8juO2S/yYnmMQnfw6fwlB0gMXMNK/y+6Nu95uIT8JOLJUkt7PZBR6xcwwp/KboYvykL3zrnHHHxpLgtexceK9ewwntFFzvt4gNB/KSLJ8UtOARfwXHRvsSXYYmVa1jho1J4EhsG42yQaXATLsLq4PoSXBD91vPEypWFf/RBMCI6yTeS/GKVLm7hnDMRZWPajaOiR5rlLVyHFcF1rFxZ+LAPgh7RSWdd/F0QZ9csBBPl1uuL6GWd9k+0i+bAk4nEyjWs8C4pvE3G4DI85OJJwc48BQ+b2HPR3PizQmLlysK5VTw50cXqXXwGDrpYUjBh/qzwmbYzvxbNjX9zJBdcR861GK7BL7Kz5fPbmxY9KvLwW1mBd00saV7Ae+b6OPwp2tDyRM6VC82Jvs2lwHk4C0vMuHPwO3wDn8Bv8IG5nwZsWDzGuuEz0QLZjE+YMWTfc+VO4JHSKDvPyTS5CJvhVX/DcFByzcjIyEiHLZO0mX0TNKTLAAAAAElFTkSuQmCC>

[image5]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAADsAAAAXCAYAAAC1Szf+AAAC/klEQVR4Xu2WWchNURTHl1lCIpkfZIiIyByeREjkwZA8ECJTJPOUITyQlCkhQyKiDJGIB0NSkjLzoMxDGVKU8P/ftfY5++zvHu69H0qdX/26d6+1T/esc/de+4hkZGRkJKkIx8EmYcJgfghcDWfBRsl0RHe4CC6GnYKcow4cC9fB8bBaMv33mAgPw3fwB+yaTOeoCo/AU7AvnAufwZ7+JDAH3obD4Wj4AE5LzBBpCu/A9aLXb4N3YV1/Eqklf/4pTIeDRX88rdjJ8BWs4cX4Dz+ElW3cVvT6LtEMkf7wK2ztxQ7Ck96YXIa7g5h0hOfgUlgvyJWXBZJe7A14PIj1E53f28Yb4Mc4nYMr4rvokib1RYufHc1QVsHPkuePrACHwgtwI2yWTJdMWrHcX4zvCeKdLb7ExjfhkzgdwQdw3r4PE72GvcGHxTPeJ4gn4NM9DXfBNkGuWNKKbWXx7UG8ncW32ph7+H6cjngjuicJ+wOv4X72mWrxkUE8L93gUdEmEt5soaQVyybiF+Vwe/SQjbk8XVE+3OuUuN8Ii5picX4WDJ/2Pom7ZjG4G+GD8+lhcXZNH1fsARt/gffidAQLfW7f54teMypO53DFTgriv4V7+Bi8Lnk2/C9wxfKc9Glp8R1BvL3FN9n4qWh3DnkLb9n3CaLXjInTOXg8Mc4jqyDY3nfCs6Itv1jSiq0Jv0m8XB29ROfPs/E1iZerg82Uy5t9hQyU/Mt1ocXD3y4D31J4dvHf5P4qFVcsl23IRXg1iHEpcn4HGy8XPWaquwmgoeicGTbmOc0jZk00Q+EWeQ0rBfEItukTonuUS6q8LBO9sXyrgg2FN9nYi+0VfQiOFvCT6PHi4KvgS9GiHVtEz22+fhKexY9EH1YZBogu1c2weZArhTOiP/YefhC9Ye49vrj4rBTttjPhfngF1k7M0GX6Aq6Aa+Fj0abpw+L4YkS5nC+J1lIGLjEugQZh4h/Bf2iE6HapEuQc3OODRAvn620afC/gecuunpGRkfF/8BMTyahQvOSxKgAAAABJRU5ErkJggg==>

[image6]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAADIAAAAXCAYAAABJXhw0AAACMUlEQVR4Xu2Wz0tUURTHT5FRJlGZUmIQKkQQtXAVKAYStRIUaxVU5CpwFYRBRREubFH/gMt+IG1aSUUU5U8KNyJSiIUQlG0KwYoM8vv1zMh5Z57z7tMQgveBD86ce9/M+3rvO3dEMjIy1oM6eBn2wLNwS3Q4wjZ4yReLcAyeh0dEP/cwvACbzJx/Qjt8Ac+JhvkGZ2CtmbMTdsHn8BecN2NJ3IR/nYNwr51UjA3wvi86tsPP8KCptYp+2RtTq4Sdov/F15IuyA04Ad+K3s9FWGInJLEJPvNFR4PoTb8zta2iN8o6t5znqaQLcl10tVcNUycF4YpwW91y9UnRIDWuTtIGuSZrDLJZkoPEwXB/4LgfyJE2yFXRJvIIDsB+uC8yI4HVBukWXY0zfiBH2iBX4BjcnXvP5vIdnlyeYdgFq5z74auYOi1duqoQtsafot1rJRjkhy8WYQ/c4Wof4TTc6OpLS/fQ2Qe/xNTpab0sAtvhB9jhBxwMwrChsHt6hmTlZ7CANFuLz8UobDM1vo7by2mCcPVn4V1XZwtnkEOuHktoEHa3x7DZ1Xltfl9bGISHYhwVEm3ZB0RvuNfUyHvR7Rl0noQE4bLfg59E2zDlc8XD8KuZZ3kJf8MyPyC69xdEn888T2C1eV8vGo5NIIiQIMel8OdD3mEzrxxOid7oXE7+lOFBesLMeyB6ituQjXAE3oG3RZ9b/uWBHURIkPWCK38UnpLoagXBi1t8MSMj4/9kEfKYeyqIF1vRAAAAAElFTkSuQmCC>

[image7]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACQAAAAXCAYAAABj7u2bAAACqElEQVR4Xu2VWahNURjH/8ZMmYlMJ1MpJUPK8HCVmVDomhUPIiGZIkVEeSAiCjmGd8lQMoRkCKU8KCXhSZExT6b//3x7nf3tdbZ7H4SX86tfd39rrXP3t9fa37eBKv+PLrRhPBjRPh74GzSiJ+kFep7OyU6XGUQf0CbxRKAxraHbaS1tk5k1FtJZtDdtSUfRNbSnWzOXPkquO9H39Bzsf/alw+gu+pFOStZV0ICeoifoGLqEvqDD/SJyk/6MPEybujVFut/Fp+lAOp5upcvpZnrcralgKT0ajU2hT5Hd0hv0Dr0HS2S6mwvoQXa4eCcd6WLt/N3k7285Rq9EY21hO6BtD1ynBRfnoWT3uvgQsjfXzkx0cS6rYTffQ5slYzo2JeC5hvoTUjIXk2vtbjGdwmTUc1SBbvQ1LKlndBPsaDTuuUpX0Mv0IT1Am2dWAK3oY7oOVm2Lk3HtuHavzqPy9KGfkb6sRVgleZSInlBPrqrcB3vPCm6NaEFnwqowoOQmJNf67QLYg3cur3C0o7fperqBfoUldQnWVwL9kW12vZAmXxfTkC0aJaeKVuHcQk4DVQPb7eJ+sErQzdRXAmoPHu2U1ryKxj3qxvdp6yTuSL8hPbqVdGhyXaI7/UF7+EHYmX+CvSdiKv1AZ5dX2O4pobduLOYMHedidW41xcBgutHFpSf4jsqExFm6JbleBlu3KJ1GV1hCccsIzKBHojE1xzcuVtc/6OISKm91V38kBfoS9rILJa6y941yLSzJ0W4s0AF27Ko6j5L84uKxsM9RBt1MP34O+5bpmJ7A+oZnFaxbb4M103d0vpv36Khq4kHYvdRi9F0UOoXcr752ZwCdB/vuhJcwRo1T75M+jLn/iIxAtlvHDIFVl/qaHvKfEFdkHhXlXqXKn/ILLgh7oV1TwuYAAAAASUVORK5CYII=>

[image8]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAADEAAAAXCAYAAACiaac3AAACxUlEQVR4Xu2WWahOURiGX7NMyRXuZB5SJFPChQiZZzdHblAikSFDIoVESIhyyJCSCxKJOiRSSEqmJGWMIiIkvK9v7b2/vc7vdFz8LrSfei7Wt9a/95q+b/9AQUHBv6QNXUkX06G0fq7XqEvH0A10Eew3pegHe9Yq2ivqKxvL6DE6hY6jr+kV2syNaUhP0DN0MF1Kn9MBboxYQu/SiXQGfUjn50aUgVb0Bz3iYuvoT7rCxebCFtfExXQij5CdWlfY7/qkI4Dh9Cvt5GIpeliLOFiCenEgQovQSx67WLKINS52i55ybTEMNm5QaG+lH7Lu3+gEtUm6WimN6Ub6jX6mN+hMP8Ch67A8DpZAd9tvyHnY5DqHdsvQPpiOMHqH+OrQvk2fZt0pWthFH9ARb4a9QIk2AvbSC7S7Gye20fFRrCbqwPLjEyxxEzrCJrvXxYTep/ju0FaOPMi6U97Qez6wzzcck2FXoorugiXXSdjJ1YaBsGTWvddk/TVU8vrJJiQ5cDy0dS1zkw3omTKlvW9ENIJVGB3v2KivtugZ52A50CXE+sMmuycZFEgWcTS0v9D7WXeKFvAiDnaA7VYlraBNc715tMN/iyqK32G9T+34FvQI8R2h/QxWrWLe0js+MAQ2cCedQ0/TJyh990fT9XEwQru9BVkSi3awyel6NIcViO/IFpWgDdI45ZG4jujawPJMzznrg5WwsujpBssFVYBJsGOeR2/CKktNHED1pNVGKfYKNglRRa8lAwLTYeN6hvZaWDn1edgaNmaBi2GWb0RMoJdgx7of+Y/On9BH7D3t62Iqy3rxJhebBqtabV3sEGxxCcrXj8jfitmwzdBiyoo+Updh/3c08Xd0O7JTSNDVVPVZSA/Tq6j+wR1JX8I+mPqeqWLGpb9s6Noph5TUNZVl7ehUWNltEPUlKIdGwRaknCooKPif+QXHbpQuf+v2eQAAAABJRU5ErkJggg==>

[image9]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACgAAAAXCAYAAAB50g0VAAACMklEQVR4Xu2VS0hVURSGfy21UiIcqYMKU6MHDqKBj8hJIKGWkj0oNGc9BpUOfAyCIIJoEhiRkcJVJAjEQeLAXuikGmizaBARhA0EgyY5iKT+xTrntu7yeG3gncT54IO7/r0v+3H2PgeIifl/aaOttJTm01p6jW63nUg2baK3aCctTm3OHDP0t/MBzTV95PcYnaSHaTf9SqtNn4wxTV/Tt9CJHU9pVS7SBbrFZLKTH+lGkyWRjlt9GMEGH0Twiu70oeMdfeqyI9DdPmTDTfQ2/UmX6Cw9azsYCmivDyN4ifQT3AadyLDLDwT5dRv20Tt0N/TQ1tNn9AXdZ/oJd2mzy6KQ/16mU9AF99PNpr0cOpGHJhNkvPC8JnlkC4Pcwk/Q83Sfvqfj0B1fC5nYEM2BnidZ2Af83VW5CCsmQvYE+RMb7rKFI4+ehG75MdeWjgro0wjZAR04EdRVQT0QdggIJ/jY5SiDbneCnoe+u1ajxgcRZLladlIG/hLUMp7U/untD3I5EknqoFf7Hr1AJ+hnRJ+1BnrTh45G+h268yFy82XgxaCWy/YL7lFCFy/9emyYoIU2IHuhZ09u4wno1l+ic9AbmA5Z5DJtN5l8IWTg5yabpm9MLZyB9qu0YYctHC3Qr8I8HaQHU5sjkcXKwuSxhnRBJ23fb6fpD1pishHoxDPOFehAN6AL+0bPmfYQOS5yu6/SUejX518+FuuCvI7kPB7FyiNkKaKnoK8eu+sxMTFr8Qd6tmj8Ax2Z7gAAAABJRU5ErkJggg==>

[image10]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEgAAAAXCAYAAACoNQllAAADD0lEQVR4Xu2XWahOURTH/8aQKWUuImOGJA/mLpEi8mAuKUmUIRJFEqLwIg+GTJcMiRRlzHAfRJleKIoHxAMPSkhk+v+tfb67zvnu7e6X73Mfzr9+dfY6a5+zzvr2Xmt/QK5cuXL9f3UnK8ko0pL0ILPIfO8U1JMsI9vJlMy9cqkNWUp2kRWkc/p2QTGxNiRTyTayCrU8axz5k+EdGe6dYH6vYckcT26RMymP0qsPuU+Wk8XkKflCpnsnxMXalJwjl8hYshb23SO8k1RB3sJefJFsIJ28A9UI5rPG2dqRz2SBs5VaVUi/rz35Sb6Gayk21iXkPWnhbFpJL0hjZ/uXvUpvqEHTYCtraMZ+h9zI2EolbYcf5Dfp4uxaHYptURjHxvoYtiC8JsDmjvbGMag7QbthE1WfvPSC78hkvITaC9sS/n2yKbaFYRwTa1uYz7GUhyVV9o3eqGxdIHvITfIIljSvk7CJ2SJ2Ntg7Zuzl1APYNku2WEysvcP1gZQHMCDY93mjitJHMiyM+5IPsFqU6BpqToQKn+z9M/ZyaSLs/YecLSZWfXNRIsI92VMFvTms1Xsdhf0qvcL4KmxitngnL1V3qU2ao5oRgwpsrFqR5+Q8rCMliolVHVrX+1Me1Qk6lbEXSdVcjsm+PhHGXQseJrVJ2dUlapKSryV/OpJ+Nq1OqY5cIYdRnNSYWPXD6/pgygMYGOwqNwWpuj+EdYlEW2COOmhJO8I4u5Wuw1psg4y91FJiFFOiQbCzjxQTqw7E2iGprUSNhM1dlxjkrMORlqrvDFp6ctTpWqoI40mJQ1CyxMupzXAfELSezAjXFYiLtYrcc2NpDmzuYG/cSSa7sVrgG1ixS6Rl/ATWQhNpL3+DnR3KJZ2edeC7DTv/VJG75BNsFUmxsc6GrSh/pjoOe2ZKKmZq75VkE+zhl0kH5yN1I6/IEbKavCRzvUOJpXqmbaFfOMsv0qzaNTrWreQZ7C+JapeS3Trl4aSzwTwyJHvDSdtQLXImis8Z9U2xsWqB6M+5fJtk7uXKlStXrvqqv7k1zgVekxcnAAAAAElFTkSuQmCC>

[image11]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACcAAAAXCAYAAACI2VaYAAACe0lEQVR4Xu2VSehPURTHv8YkUzamkrlEypApCYkQSZlWyuq/EJFYoETERrJBShFKZKGMIUlkQSKZizLGimRI+H6de987977fW1nY/L71qXfOPffd8+499zygqab+v/qRZbnTaQBZQbaTOdlYVGsyl2wjq0mvdLjQOLKBbCQjs7FCQ8kOcpv8ImfS4UJTyUuyikwjV8jxJAJoT07C3jGZrCOvyQQfRK0lD8gCspQ8gX10RWPJcjKafEfj5NqQV7CXRnUnn5HudAt5Tzo6n3bwKWkbbG3GbzKmiABmwNYe4nwV1SU3D/bCUZn/Ornk7DvktLOl6bC5k4K9i3wqh/9KO65T0xHXqi653bAF+md+JaI52pVusJhDSYR9kPybgn0XVh65lPDl3OlVl9xR2AJ5cZ8I/h5kcHjen0QAw4J/b7BVg4/L4UIfyMPc6VWX3AWUSXjpQsivOlLR+ySiYo3Fy6M1GiWhWhW10sSzuZM6D1ugZ+aPyamQx4fnfUlEmdyxYH8jj8rhQkrsTe70UnLncid1BLZAn8yvtiG/bu6g8HwgiQCGB/+eYOvW6/bm+kju5U6vuuR2ojw+r4vkC2lFOpGfqPa+ibC564N9C9Xj0/y6tQspQEeYawpsgZmZX8dzytlXyU1nS0tgc0cEezOsbXSIAbByUcxK50vUjvwg11A2zCg14fuwlhKlOvsK62NRi2E72dv5DsOSjhoIa97znU8/gXeo1jRmw2pAV1y9Rmjb9Uvp6uL6khfkIFlDnsF+Pbm2wm6jfnOq1RukSxIBzCJvyRbYr/M5rOX8k7SjahkLUe15XtqBRbBYnUgjqUa1MUq0czbWVFNNef0B81KWXD8VdfAAAAAASUVORK5CYII=>

[image12]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAB0AAAAXCAYAAAD3CERpAAAB3ElEQVR4Xu2UTShuURSGl4s7kJCJvxJCiQyuEpKQUsTM30gZGSiRGN2RiJlMkFKEEhkov0mSGDExIAwoBqYkkfAu65zz7b0+Z6DMfG89dfa719rrnH3W3kQh/QalgVZtGsoAHWAQ1Ko5V39AHRgAXSDJnhblgCFwBN7Aqj3tqQJcg05QCXbAghVB9BcskaxRBnrBLSg2g1iFoA0UgGf6umg4uAE9hhcPHsjemXZwB6IMj7/4AkQYniW/ovXgHfxT/j7YNsbHYMUYs6pIckuV78mv6AhJYrryuQDn8FfEkcRMWxHyouz/V74nv6JzJIm6KRYdPwFkOc8TVgRRruOPKd+TX9FNCixuihuJfW5GbpavFuc59nXTeeKia9qENkgSE5XvFs0GRc7zuBURKDqvfE9cdF2b0CxJYory+Xiwz52c6TxPWhFEeY4/qnxPfkWHKbCNprbAIwgD0eCVgrexhCS3T/meuChvpVY5SWK18s/AsjHeBYfGmNVMkpuv/E9FghewR8EHmS+HE5Kj44r/4xPJOXTVRPLlyYY3Q/IylmpIbgy+ru4d+FY5B7FGXCq4AlOgG1yCFmPeVT84JbkuuRcOQIwV8U3xDvDRaKDgM2uKu7yRJJZ3MKSQflYfPn1tQG6KaWUAAAAASUVORK5CYII=>

[image13]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACIAAAAXCAYAAABu8J3cAAACA0lEQVR4Xu2UP0iVURjGH00EwUEdUhMNQ5MIM0RBMcVEEBTcEhQkcCiHIpU2h8BIsKHCqRa9RAWiCDmIirqYEaKTi4NDSS0NLSEhCPq8vufUue/nn+Bucn/wG87znfud97vnPQdIkuT/uEwf0TqaSYtpB+0OJzmu0Ad0mLaZZwlzmx4Yf9CacBJ03jdo0U10mU7EzUiQRvqdrtEZOkjzwgnkAnTO4yDLob/p3SBLiAYas6GhHfpPVZr8E100WTotMJlF2iFCPc4u5BW0EOmfEPkH92hakGXTFXo9yELu0Tc2FG7Rj3SULtENaHEh76GF5Jt80uW5Ji+kX+gNk9+nb2mqyY+opb9olRuX0Z/QXvHM4/gFpVklv2ZyoQjadxVu3EvfQfvtWDIQ3bNxuk9L3HgOuqBtYl/IVZN7fDFy3D/glCJO4hl0gR43li+RsW3CKZfLCTqJp9DTVW0fWKTz1xG/b0PQBeTyEkbc2G7BAt2lKSb39EM/QnrmM/5tUwR5gVxeW4jv/NfQheW2FRrduMVPcMjvpk3m6UN8T1yiq4g28F+e09ZgnEV3oA3qkZdtQo+xR/riD20OMs9D6JVgT4ecOtmBcpMfIQ0oxzZGn0AXnKUXgzmCNN5XOkYH6DbtDCc45GS9RLQIj6z3woYhpbSL3rQPAmT75LjfQfROSZLk/HMIOXNexFPcf04AAAAASUVORK5CYII=>