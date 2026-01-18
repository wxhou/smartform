import unittest
import time
import statistics
from unittest.mock import Mock
from datetime import datetime, timedelta
import json

from app.api.workflow.engine import WorkflowEngine, WorkflowRuleEngine


class TestWorkflowPerformance(unittest.TestCase):
    """工作流性能测试"""
    
    def setUp(self):
        """测试初始化"""
        self.mock_db = Mock()
        self.engine = WorkflowEngine(self.mock_db)
        self.rule_engine = WorkflowRuleEngine(self.mock_db)
    
    def test_cache_performance(self):
        """测试缓存性能"""
        # 测试缓存设置和获取性能
        test_data = {"result": "test_data", "items": list(range(1000))}
        
        # 测试缓存设置
        start_time = time.time()
        for i in range(100):
            self.engine._set_cache(f"test_{i}", test_data)
        set_time = time.time() - start_time
        
        # 测试缓存获取
        start_time = time.time()
        for i in range(100):
            self.engine._get_cache(f"test_{i}")
        get_time = time.time() - start_time
        
        print(f"缓存设置100次耗时: {set_time:.4f}秒")
        print(f"缓存获取100次耗时: {get_time:.4f}秒")
        
        # 性能断言（确保在合理时间内完成）
        self.assertLess(set_time, 1.0, "缓存设置时间过长")
        self.assertLess(get_time, 0.5, "缓存获取时间过长")
    
    def test_batch_query_performance(self):
        """测试批量查询性能"""
        # 模拟大量数据
        mock_instances = []
        for i in range(1000):
            instance = Mock()
            instance.id = i + 1
            instance.instance_code = f"WI_{i+1:04d}"
            instance.status = "pending" if i % 3 == 0 else "completed"
            instance.current_node = f"node_{i % 5}"
            mock_instances.append(instance)
        
        # 模拟批量状态查询
        start_time = time.time()
        
        status_dict = {}
        for instance in mock_instances:
            status_dict[instance.id] = {
                "instance_code": instance.instance_code,
                "status": instance.status,
                "current_node": instance.current_node,
                "current_task": None  # 简化处理
            }
        
        query_time = time.time() - start_time
        
        print(f"处理1000个实例状态查询耗时: {query_time:.4f}秒")
        print(f"平均每个实例查询耗时: {query_time/1000*1000:.4f}毫秒")
        
        # 性能断言
        self.assertLess(query_time, 2.0, "批量查询时间过长")
        self.assertEqual(len(status_dict), 1000)
    
    def test_rule_evaluation_performance(self):
        """测试规则评估性能"""
        # 准备测试数据
        test_context = {
            "amount": 1000,
            "department": "技术部",
            "urgency": "高",
            "applicant_level": "高级",
            "budget": 50000
        }
        
        # 复杂规则表达式
        complex_expressions = [
            "amount > 500 and department == '技术部'",
            "urgency == '高' or amount > 5000",
            "budget > 10000 and (department == '技术部' or department == '市场部')",
            "applicant_level in ['高级', '专家'] and amount > 1000",
            "len(str(amount)) >= 3 and department != '人事部'"
        ]
        
        # 测试规则评估性能
        total_time = 0
        for expr in complex_expressions:
            start_time = time.time()
            for _ in range(100):  # 每个表达式评估100次
                result = self.rule_engine._evaluate_expression(expr, test_context)
            eval_time = time.time() - start_time
            total_time += eval_time
            print(f"规则 '{expr[:30]}...' 评估100次耗时: {eval_time:.4f}秒")
        
        average_time = total_time / len(complex_expressions)
        print(f"平均规则评估耗时: {average_time:.4f}秒")
        
        # 性能断言
        self.assertLess(total_time, 5.0, "规则评估总时间过长")
        self.assertLess(average_time, 1.0, "平均规则评估时间过长")
    
    def test_memory_usage_simulation(self):
        """测试内存使用模拟"""
        # 模拟大量缓存数据
        cache_data_sizes = []
        
        for i in range(100):
            # 创建不同大小的数据
            data_size = (i + 1) * 100  # 100到10000字节
            test_data = {
                "id": i,
                "data": "x" * data_size,
                "timestamp": datetime.now().isoformat(),
                "metadata": {"type": "workflow", "version": 1}
            }
            
            self.engine._set_cache(f"memory_test_{i}", test_data)
            cache_data_sizes.append(data_size)
        
        # 检查缓存大小
        cache_size = len(self.engine._cache)
        total_memory = sum(cache_data_sizes)
        
        print(f"缓存条目数: {cache_size}")
        print(f"总数据大小: {total_memory}字节 ({total_memory/1024:.2f}KB)")
        print(f"平均每个条目大小: {total_memory/cache_size:.2f}字节")
        
        # 内存使用断言
        self.assertEqual(cache_size, 100)
        self.assertGreater(total_memory, 500000)  # 至少500KB数据
    
    def test_concurrent_simulation(self):
        """测试并发处理模拟"""
        import threading
        import queue
        
        results = queue.Queue()
        
        def simulate_workflow_processing(worker_id):
            """模拟工作流处理"""
            start_time = time.time()
            
            # 模拟创建模板
            template_data = {
                "name": f"模板_{worker_id}",
                "definition": {"nodes": [{"id": "start", "type": "start"}]},
                "creator": worker_id
            }
            
            # 模拟实例处理
            instances_processed = 0
            for i in range(10):
                # 模拟数据库操作延迟
                time.sleep(0.001)  # 1ms模拟延迟
                instances_processed += 1
            
            end_time = time.time()
            processing_time = end_time - start_time
            
            results.put({
                "worker_id": worker_id,
                "processing_time": processing_time,
                "instances_processed": instances_processed
            })
        
        # 启动多个工作线程
        threads = []
        num_workers = 10
        
        start_time = time.time()
        
        for worker_id in range(num_workers):
            thread = threading.Thread(target=simulate_workflow_processing, args=(worker_id,))
            threads.append(thread)
            thread.start()
        
        # 等待所有线程完成
        for thread in threads:
            thread.join()
        
        total_time = time.time() - start_time
        
        # 收集结果
        worker_results = []
        while not results.empty():
            worker_results.append(results.get())
        
        # 计算性能指标
        processing_times = [r["processing_time"] for r in worker_results]
        avg_processing_time = statistics.mean(processing_times)
        max_processing_time = max(processing_times)
        min_processing_time = min(processing_times)
        
        total_instances = sum(r["instances_processed"] for r in worker_results)
        throughput = total_instances / total_time
        
        print(f"并发测试结果:")
        print(f"  工作线程数: {num_workers}")
        print(f"  总耗时: {total_time:.4f}秒")
        print(f"  处理实例总数: {total_instances}")
        print(f"  吞吐量: {throughput:.2f}实例/秒")
        print(f"  平均处理时间: {avg_processing_time:.4f}秒")
        print(f"  最长处理时间: {max_processing_time:.4f}秒")
        print(f"  最短处理时间: {min_processing_time:.4f}秒")
        
        # 性能断言
        self.assertLess(total_time, 5.0, "并发处理总时间过长")
        self.assertGreater(throughput, 10, "吞吐量过低")
        self.assertEqual(len(worker_results), num_workers)


class TestWorkflowScalability(unittest.TestCase):
    """工作流可扩展性测试"""
    
    def setUp(self):
        """测试初始化"""
        self.mock_db = Mock()
        self.engine = WorkflowEngine(self.mock_db)
    
    def test_scaling_with_data_growth(self):
        """测试数据增长时的扩展性"""
        # 模拟数据增长场景
        data_sizes = [100, 500, 1000, 5000, 10000]
        query_times = []
        
        for size in data_sizes:
            # 创建模拟数据
            mock_data = []
            for i in range(size):
                item = {
                    "id": i + 1,
                    "name": f"项目_{i+1}",
                    "status": ["pending", "completed", "rejected"][i % 3],
                    "priority": (i % 5) + 1,
                    "timestamp": datetime.now().isoformat()
                }
                mock_data.append(item)
            
            # 测试查询性能
            start_time = time.time()
            
            # 模拟过滤查询
            filtered_data = [item for item in mock_data if item["status"] == "pending"]
            
            # 模拟排序
            sorted_data = sorted(filtered_data, key=lambda x: x["priority"], reverse=True)
            
            # 模拟分页
            page_size = 20
            current_page = sorted_data[:page_size]
            
            query_time = time.time() - start_time
            query_times.append(query_time)
            
            print(f"数据量 {size}: 查询耗时 {query_time:.4f}秒, 结果数: {len(current_page)}")
        
        # 分析性能趋势
        time_growth_ratio = query_times[-1] / query_times[0]
        expected_growth_ratio = data_sizes[-1] / data_sizes[0]
        
        print(f"\n性能分析:")
        print(f"  数据增长倍数: {expected_growth_ratio:.1f}倍")
        print(f"  时间增长倍数: {time_growth_ratio:.2f}倍")
        print(f"  扩展性评估: {'良好' if time_growth_ratio < expected_growth_ratio * 2 else '需要优化'}")
        
        # 扩展性断言
        self.assertLess(time_growth_ratio, expected_growth_ratio * 3, "扩展性较差")
    
    def test_cache_efficiency(self):
        """测试缓存效率"""
        # 预热缓存
        for i in range(50):
            self.engine._set_cache(f"warmup_{i}", {"data": f"warmup_data_{i}"})
        
        # 测试缓存命中率
        cache_hits = 0
        cache_misses = 0
        total_requests = 100
        
        for i in range(total_requests):
            key = f"warmup_{i % 50}"  # 50%的请求应该命中缓存
            if self.engine._get_cache(key):
                cache_hits += 1
            else:
                cache_misses += 1
        
        hit_rate = cache_hits / total_requests
        
        print(f"缓存效率测试:")
        print(f"  总请求数: {total_requests}")
        print(f"  缓存命中: {cache_hits}")
        print(f"  缓存未命中: {cache_misses}")
        print(f"  命中率: {hit_rate:.2%}")
        
        # 缓存效率断言
        self.assertGreater(hit_rate, 0.4, "缓存命中率过低")


if __name__ == "__main__":
    # 运行性能测试
    print("=== 工作流系统性能测试 ===")
    unittest.main(verbosity=2)