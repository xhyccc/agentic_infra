use iceoryx2::prelude::*;
use iceoryx2::service;
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use serde::{Deserialize, Serialize};
use serde_json;
use std::sync::Arc;

#[pyfunction]
fn hello_world() -> PyResult<String> {
    Ok("Hello from iceoryx2 adapter!".to_string())
}

#[pyclass]
struct _Iceoryx2Publisher {
    service_name: String,
    topic: String,
    publisher: Option<service::publisher::Publisher<service::dynamic_data::DynamicSample>>,
}

#[pymethods]
impl _Iceoryx2Publisher {
    #[new]
    #[pyo3(signature = (service_name: &str, topic: &str))]
    fn new(service_name: &str, topic: &str) -> PyResult<Self> {
        let service_name = service_name.to_string();
        let topic = topic.to_string();

        let service = service::Service::new(&service_name)
            .create()
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string()))?;

        let publisher = service
            .publisher()
            .dynamic_data()
            .create_with_header::<service::dynamic_data::NoHeaderHeader>()
            .open(&topic)
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string()))?;

        Ok(Self {
            service_name,
            topic,
            publisher: Some(publisher),
        })
    }

    #[pyo3(signature = (data: PyBytes))]
    fn publish(&mut self, data: PyBytes) -> PyResult<()> {
        if let Some(ref publisher) = self.publisher {
            let sample = publisher.loan_uninit().map_err(|e| {
                PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string())
            })?;

            let payload = data.as_bytes();
            if sample.payload_mut().write_from_slice(payload).is_err() {
                return Err(PyErr::new::<pyo3::exceptions::PyValueError, _>(
                    "Payload too large for sample".to_string(),
                ));
            }

            publisher.send_sample(sample).map_err(|e| {
                PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string())
            })?;
        }

        Ok(())
    }

    #[pyo3(signature = (size: usize))]
    fn loan_sample(&self, size: usize) -> PyResult<PyBytes> {
        if let Some(ref publisher) = self.publisher {
            let sample = publisher.loan_uninit().map_err(|e| {
                PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string())
            })?;

            // Return reference to loaned memory
            let payload = unsafe { std::slice::from_raw_parts(
                sample.payload_mut().as_mut_ptr(),
                sample.payload().len(),
            ) };
            Ok(PyBytes::new_bound(payload.to_vec()))
        } else {
            Err(PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(
                "Publisher not initialized".to_string(),
            ))
        }
    }

    #[pyo3(signature = (sample: PyBytes))]
    fn release_sample(&self, sample: PyBytes) -> PyResult<()> {
        // In actual implementation, this would release the sample back to pool
        Ok(())
    }
}

#[pyclass]
struct _Iceoryx2Subscriber {
    service_name: String,
    topic: String,
    subscriber: Option<service::subscriber::Subscriber<service::dynamic_data::DynamicSample>>,
}

#[pymethods]
impl _Iceoryx2Subscriber {
    #[new]
    #[pyo3(signature = (service_name: &str, topic: &str))]
    fn new(service_name: &str, topic: &str) -> PyResult<Self> {
        let service_name = service_name.to_string();
        let topic = topic.to_string();

        let service = service::Service::new(&service_name)
            .discover()
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string()))?;

        let subscriber = service
            .subscriber()
            .dynamic_data()
            .create_with_header::<service::dynamic_data::NoHeaderHeader>()
            .open(&topic)
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string()))?;

        Ok(Self {
            service_name,
            topic,
            subscriber: Some(subscriber),
        })
    }

    fn subscribe(&self) -> PyResult<()> {
        Ok(())
    }

    #[pyo3(signature = (timeout_ms: u64 = 1000))]
    fn receive(&self, timeout_ms: u64) -> PyResult<Option<PyBytes>> {
        if let Some(ref subscriber) = self.subscriber {
            let has_received = subscriber.receive().map_err(|e| {
                PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(e.to_string())
            })?;

            if let Some(sample) = has_received {
                let payload = sample.payload();
                Ok(Some(PyBytes::new_bound(payload.to_vec())))
            } else {
                Ok(None)
            }
        } else {
            Err(PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(
                "Subscriber not initialized".to_string(),
            ))
        }
    }

    fn has_data(&self) -> PyResult<bool> {
        Ok(false) // Placeholder
    }
}

#[pymodule]
fn iceoryx2_adapter(_py: Python, m: &BoundModule) -> PyResult<()> {
    m.add_class::<_Iceoryx2Publisher>()?;
    m.add_class::<_Iceoryx2Subscriber>()?;
    m.add_function(wrap_pyfunction!(hello_world))?;
    Ok(())
}
